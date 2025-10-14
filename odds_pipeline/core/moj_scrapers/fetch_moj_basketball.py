"""
Fetch MoJ odds using Selenium (headless browser automation)
This method works by automating a real browser to extract odds data.
"""

import os
import json
import time
from pathlib import Path
from datetime import datetime
from typing import Optional, List, Dict

import pandas as pd
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, NoSuchElementException
from webdriver_manager.chrome import ChromeDriverManager


# Base URL for Basketball betting
Basketball_BASE_URL = "https://miseojeu.lotoquebec.com/en/betting-offer/Basketball"

# League URL mappings (will be auto-discovered on first run)
LEAGUE_URLS = {}

# Directory for saving Basketball data
BASKETBALL_DATA_DIR = Path(__file__).parent.parent.parent / "sports_data" / "basketball"
BASKETBALL_DATA_DIR.mkdir(parents=True, exist_ok=True)


def discover_Basketball_leagues(headless: bool = True) -> dict:
    """
    Scan MoJ website to discover all available Basketball leagues
    
    Args:
        headless: Run browser in background
    
    Returns:
        Dictionary mapping league names to URLs
    """
    driver = None
    try:
        print(f"\n{'='*60}")
        print("DISCOVERING Basketball LEAGUES")
        print(f"{'='*60}")
        
        driver = create_driver(headless=headless)
        
        print(f"\n[INFO] Loading: {Basketball_BASE_URL}")
        driver.get(Basketball_BASE_URL)
        # Wait for page to be ready
        WebDriverWait(driver, 10).until(
            lambda d: d.execute_script('return document.readyState') == 'complete'
        )
        
        # Accept cookies if popup appears (Didomi cookie manager)
        try:
            print("[INFO] Checking for cookie consent...")
            cookie_button = WebDriverWait(driver, 5).until(
                EC.element_to_be_clickable((By.ID, "didomi-notice-agree-button"))
            )
            cookie_button.click()
            print("[INFO] Cookies accepted")
            # Brief wait for cookie banner to disappear
            time.sleep(0.5)
        except TimeoutException:
            print("[INFO] No cookie popup found")
        except Exception as e:
            print(f"[INFO] Cookie handling skipped")
        
        # Click the Basketball menu to expand it
        try:
            print("[INFO] Clicking Basketball menu to expand leagues...")
            
            # Try multiple methods to find and click the Basketball menu
            clicked = False
            
            # Method 1: By onclick attribute
            try:
                Basketball_link = driver.find_element(By.CSS_SELECTOR, "a[onclick*='ouvrirActivite(28)']")
                Basketball_link.click()
                clicked = True
            except:
                pass
            
            # Method 2: By span text containing "Basketball"
            if not clicked:
                try:
                    spans = driver.find_elements(By.TAG_NAME, "span")
                    for span in spans:
                        if span.get_attribute("id") and "nomActivite-28" in span.get_attribute("id"):
                            parent_link = span.find_element(By.XPATH, "..")
                            parent_link.click()
                            clicked = True
                            break
                except:
                    pass
            
            if clicked:
                # Wait for menu to expand by checking for league elements
                try:
                    WebDriverWait(driver, 5).until(
                        EC.presence_of_element_located((By.CSS_SELECTOR, "li[idactivite]"))
                    )
                    print("[INFO] Basketball menu expanded")
                except TimeoutException:
                    print("[WARNING] Menu may not have expanded properly")
            else:
                print("[WARNING] Could not find Basketball menu to click")
                
        except Exception as e:
            print(f"[WARNING] Error clicking Basketball menu: {e}")
        
        discovered_leagues = {}
        
        # Try to find league links from the menu structure
        try:
            # Look for the specific MoJ menu structure
            # Parent: <li idactivite="1257"><div><a><span>U-20 World Cup</span></a></div>
            #   Child: <ul><li idactivite="1258"><div><a href="...matches"><span>Matches</span></a></div></li></ul>
            # We want the nested "Matches" link with the league name from parent
            
            # Method 1: Find parent league items (with timeout)
            print("\n[INFO] Searching for league elements...")
            
            try:
                WebDriverWait(driver, 10).until(
                    EC.presence_of_element_located((By.CSS_SELECTOR, "li[idactivite]"))
                )
            except TimeoutException:
                print("[ERROR] Timeout waiting for league elements")
                return {}
            
            parent_items = driver.find_elements(By.CSS_SELECTOR, "li[idactivite]")
            
            print(f"[INFO] Found {len(parent_items)} potential leagues")
            
            for idx, parent in enumerate(parent_items, 1):
                if idx % 10 == 0:
                    print(f"[PROGRESS] Processing item {idx}/{len(parent_items)}... ({len(discovered_leagues)} found)")
                
                try:
                    # Get the first link which should have the league name
                    link = parent.find_element(By.TAG_NAME, "a")
                    href = link.get_attribute("href")
                    
                    # Get the name from span
                    span = link.find_element(By.TAG_NAME, "span")
                    name = span.text.strip()
                    
                    # Remove bet count from name (e.g., "(45)")
                    name = name.split("(")[0].strip()
                    
                    # Case 1: This is a "Matches" link - get parent league name
                    if name == "Matches" and href and "matches" in href.lower():
                        # Try to find parent league name
                        try:
                            # Navigate up: li -> ul -> li (parent league)
                            parent_ul = parent.find_element(By.XPATH, "..")
                            parent_league_li = parent_ul.find_element(By.XPATH, "..")
                            
                            # Get the league name from parent
                            parent_link = parent_league_li.find_element(By.TAG_NAME, "a")
                            parent_span = parent_link.find_element(By.TAG_NAME, "span")
                            league_name = parent_span.text.strip().split("(")[0].strip()
                            
                            # Make sure href is absolute URL
                            if not href.startswith("http"):
                                href = f"https://miseojeu.lotoquebec.com/{href}"
                            
                            if league_name and league_name not in discovered_leagues:
                                discovered_leagues[league_name] = href
                                print(f"[FOUND] {league_name}")
                        except:
                            # Couldn't find parent, skip
                            pass
                    
                    # Case 2: Direct matches link (league name is in the same element)
                    elif href and "matches" in href.lower() and name and name != "Matches":
                        # Make sure href is absolute URL
                        if not href.startswith("http"):
                            href = f"https://miseojeu.lotoquebec.com/{href}"
                        
                        if name not in discovered_leagues:
                            discovered_leagues[name] = href
                            print(f"[FOUND] {name}")
                        
                except Exception:
                    # Skip items that don't match the expected structure
                    continue
            
            # Method 2: Fallback - look for any links with /Basketball/ and /matches
            if not discovered_leagues:
                print("[INFO] Trying fallback method...")
                
                all_links = driver.find_elements(By.CSS_SELECTOR, "a[href*='/Basketball/'][href*='/matches']")
                for link in all_links:
                    try:
                        href = link.get_attribute("href")
                        text = link.text.strip()
                        
                        if href and text and len(text) > 3:
                            # Clean up name
                            text = text.split("(")[0].strip()
                            
                            if text and text not in discovered_leagues:
                                discovered_leagues[text] = href
                                print(f"[FOUND] {text}")
                    except:
                        continue
        
        except Exception as e:
            print(f"[ERROR] Discovery failed: {e}")
        
        if discovered_leagues:
            print(f"\n[SUCCESS] Discovered {len(discovered_leagues)} leagues")
        else:
            print("\n[INFO] No leagues auto-discovered, using default list")
            discovered_leagues = LEAGUE_URLS.copy()
        
        return discovered_leagues
        
    except Exception as e:
        print(f"[ERROR] Failed to discover leagues: {e}")
        return LEAGUE_URLS.copy()
        
    finally:
        if driver:
            driver.quit()


def create_driver(headless: bool = True) -> webdriver.Chrome:
    """
    Create and configure a Chrome WebDriver
    
    Args:
        headless: Run browser in background (no visible window)
    
    Returns:
        Configured Chrome WebDriver
    """
    options = Options()
    
    if headless:
        options.add_argument('--headless=new')  # Use new headless mode
    
    # Performance and stability options
    options.add_argument('--no-sandbox')
    options.add_argument('--disable-dev-shm-usage')
    options.add_argument('--disable-gpu')
    options.add_argument('--disable-extensions')
    options.add_argument('--disable-infobars')
    options.add_argument('--disable-blink-features=AutomationControlled')  # Hide automation
    
    # Set window size (smaller window)
    options.add_argument('--window-size=1024,768')
    
    # User agent to look more like a real browser
    options.add_argument('user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36')
    
    # Additional options to avoid detection
    options.add_experimental_option("excludeSwitches", ["enable-automation"])
    options.add_experimental_option('useAutomationExtension', False)
    options.add_argument('--disable-blink-features=AutomationControlled')
    
    # Suppress logging
    options.add_argument('--log-level=3')
    
    # Set page load strategy to 'eager' - don't wait for all images/stylesheets
    options.page_load_strategy = 'eager'
    
    # Create driver with automatic ChromeDriver management
    service = Service(ChromeDriverManager().install())
    driver = webdriver.Chrome(service=service, options=options)
    
    # Remove webdriver property to avoid detection
    driver.execute_cdp_cmd('Page.addScriptToEvaluateOnNewDocument', {
        'source': '''
            Object.defineProperty(navigator, 'webdriver', {
                get: () => undefined
            })
        '''
    })
    
    # Set timeouts
    driver.set_page_load_timeout(30)
    driver.implicitly_wait(3)  # Reduced from 10s - use explicit waits for critical elements
    
    return driver


def scrape_moj_odds(driver: webdriver.Chrome, league_url: str, league_name: str) -> List[Dict]:
    """
    Scrape Match Winner odds data from MoJ website for a specific league.
    Specifically targets Home/Draw/Away (1X2) betting markets only.
    
    Args:
        driver: Selenium WebDriver instance
        league_url: URL of the league page
        league_name: Name of the league
    
    Returns:
        List of match dictionaries with Match Winner odds data (home, draw, away)
    """
    print(f"\n[INFO] Loading: {league_url}")
    driver.get(league_url)
    
    # Accept cookies if popup appears (Didomi cookie manager)
    try:
        cookie_button = WebDriverWait(driver, 3).until(
            EC.element_to_be_clickable((By.ID, "didomi-notice-agree-button"))
        )
        cookie_button.click()
        time.sleep(0.5)  # Brief wait for banner to disappear
    except:
        pass  # No cookie popup or already accepted
    
    # Basketball: Need to expand "Match winner - 2 way" section to see moneyline
    try:
        # Try to click "Match winner - 2 way" expand button
        time.sleep(1)
        try:
            expand_buttons = driver.find_elements(By.CSS_SELECTOR, "img[name='Match winner - 2 way']")
            if expand_buttons:
                for btn in expand_buttons:
                    try:
                        btn.click()
                        print("[INFO] Expanded 'Match winner - 2 way' section")
                        time.sleep(1)  # Wait longer after clicking
                    except:
                        pass
            else:
                # Try alternative: click by h3 text
                try:
                    h3_elements = driver.find_elements(By.TAG_NAME, "h3")
                    for h3 in h3_elements:
                        if "Match winner - 2 way" in h3.text or "Match winner" in h3.text:
                            h3.click()
                            print("[INFO] Clicked Match winner section")
                            time.sleep(1)
                            break
                except:
                    pass
        except:
            print("[INFO] Could not find expand button")
        
        # Progressive scrolling to trigger ALL lazy loading
        print("[INFO] Progressive scrolling to load all matches...")
        last_height = driver.execute_script("return document.body.scrollHeight")
        scroll_attempts = 0
        max_scroll_attempts = 10
        
        while scroll_attempts < max_scroll_attempts:
            # Scroll down in steps (25%, 50%, 75%, 100%)
            for position in [0.25, 0.5, 0.75, 1.0]:
                scroll_to = int(last_height * position)
                driver.execute_script(f"window.scrollTo(0, {scroll_to});")
                time.sleep(0.5)
            
            # Wait for new content to load
            time.sleep(1.5)
            
            # Check if page height changed (new content loaded)
            new_height = driver.execute_script("return document.body.scrollHeight")
            if new_height == last_height:
                # No new content loaded, we're done
                print(f"[INFO] Finished scrolling after {scroll_attempts + 1} attempts")
                break
            
            last_height = new_height
            scroll_attempts += 1
        
        # Final scroll to top to ensure everything is in view
        driver.execute_script("window.scrollTo(0, 0);")
        time.sleep(0.5)
        
        # Wait for content to be present (basketball uses gabarit1colonne for 2-way)
        try:
            WebDriverWait(driver, 10).until(
                EC.presence_of_element_located((By.CSS_SELECTOR, "td.gabarit1colonne1.selectable"))
            )
            print(f"[INFO] Found match elements")
        except TimeoutException:
            print(f"[WARNING] Timeout waiting for match elements")
            # Debug: check what's on the page
            all_tds = driver.find_elements(By.TAG_NAME, "td")
            print(f"[DEBUG] Found {len(all_tds)} total td elements on page")
    except Exception as e:
        print(f"[WARNING] Scrolling/expanding failed: {e}")
    
    # Save page source for debugging (optional - uncomment if needed)
    # timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    # html_file = RAW_DIR / f"{league_name.replace(' ', '_')}_{timestamp}.html"
    # html_file.write_text(driver.page_source, encoding='utf-8')
    # print(f"[INFO] Saved HTML to: {html_file.name}")
    
    # Extract odds data
    matches = []
    
    # Find table rows with match data
    try:
        # Wait for odds elements to be present AND have text content (2-way markets)
        try:
            WebDriverWait(driver, 15).until(
                EC.presence_of_element_located((By.CSS_SELECTOR, "td.gabarit1colonne1.selectable span.souligne"))
            )
            # No additional sleep needed - WebDriverWait already ensures elements are present
        except TimeoutException:
            print("[WARNING] Timeout waiting for match elements with odds")
            return matches
        
        # Look for TEAM 1 cells (gabarit1colonne1) ONLY in the "Match winner - 2 way" section
        # This specifically targets 2-way moneyline only (excludes point spreads)
        # The moneyline section is in div[expandableid="1001"]
        try:
            moneyline_section = driver.find_element(By.CSS_SELECTOR, "div[expandableid='1001']")
            home_cells = moneyline_section.find_elements(By.CSS_SELECTOR, "td.gabarit1colonne1.selectable")
            print(f"[INFO] Found {len(home_cells)} potential 2-way moneyline bets in expandableid=1001")
        except:
            # Fallback: get all cells but filter out point spreads later
            home_cells = driver.find_elements(By.CSS_SELECTOR, "td.gabarit1colonne1.selectable")
            print(f"[INFO] Found {len(home_cells)} potential 2-way bets (will filter point spreads)")
        
        if not home_cells:
            print("[WARNING] No match data found on page")
            return matches
        
        # For each team 1 cell, find its team 2 sibling (2-way market)
        for idx, home_cell in enumerate(home_cells, 1):
            try:
                # Get the parent row
                parent = home_cell.find_element(By.XPATH, "..")
                
                # Find team 2 (gabarit1colonne2) cell in same row
                away_cell = parent.find_element(By.CSS_SELECTOR, "td.gabarit1colonne2.selectable")
                
                # Validate this is a 2-way moneyline bet (should have both: team 1, team 2)
                if not (home_cell and away_cell):
                    continue
                
                # Basketball: cells might not have .text immediately visible
                # Use descactivite attribute instead (more reliable)
                home_desc = home_cell.get_attribute("descactivite")
                away_desc = away_cell.get_attribute("descactivite")
                
                if not (home_desc and away_desc):
                    continue
                
                # Extract match time from the row
                match_time = None
                match_date = None
                try:
                    # Look for time cell in the row
                    time_cell = parent.find_element(By.CSS_SELECTOR, "td.colonneHeureAvecIcones")
                    time_text = time_cell.text.strip().split('\n')[0]  # Get first line (time)
                    if time_text and ':' in time_text:
                        match_time = time_text
                    
                    # Try to find date from nearby date headers
                    try:
                        # Look backwards in the DOM for the date div
                        date_elem = driver.execute_script("""
                            let row = arguments[0];
                            let current = row.previousElementSibling;
                            while (current) {
                                let dateDiv = current.querySelector('.titreDate');
                                if (dateDiv) return dateDiv.textContent.trim();
                                current = current.previousElementSibling;
                            }
                            return null;
                        """, parent)
                        if date_elem:
                            match_date = date_elem
                    except:
                        pass
                except:
                    pass
                
                # Extract match data (2-way markets - no draw)
                match_data = extract_from_cells_2way(home_cell, away_cell, league_name, idx)
                if match_data:
                    # Add datetime information
                    if match_date and match_time:
                        try:
                            # Combine date and time (format: "2025-10-12" + "16:00")
                            datetime_str = f"{match_date} {match_time}"
                            match_data["match_datetime_utc"] = pd.to_datetime(datetime_str, errors='coerce')
                        except:
                            pass
                    
                    matches.append(match_data)
                    if len(matches) % 10 == 0:
                        print(f"[PROGRESS] Extracted {len(matches)} matches...")
                elif idx <= 3:
                    # Debug why extraction failed for first few rows
                    home_desc = home_cell.get_attribute("descactivite")
                    print(f"[DEBUG] Row {idx} extract failed: home_desc={home_desc}")
            except Exception as e:
                # Skip this match if we can't find all three cells
                if idx <= 3:
                    print(f"[DEBUG] Row {idx} exception: {e}")
                continue
        
        print(f"[SUCCESS] Extracted {len(matches)} matches from {league_name}")
        return matches
        
    except Exception as e:
        print(f"[ERROR] Failed to find match data: {e}")
        return matches


def extract_from_cells_2way(home_cell, away_cell, league_name: str, idx: int) -> Optional[Dict]:
    """
    Extract match data from MoJ 2-way moneyline selectable cells (Basketball)
    
    Based on HTML:
    <td class="gabarit1colonne1 colonneCentre selectable" descactivite="Edmonton">
      <span class="souligne">Edmonton<br>1.55</span>
    </td>
    """
    try:
        match_data = {
            "league": league_name,
        }
        
        # Extract team 1 and odds
        try:
            home_team = home_cell.get_attribute("descactivite")
            
            # Skip if this is a point spread bet (contains "+/-" and "pt(s)")
            if home_team and ('+' in home_team or '-' in home_team) and 'pt' in home_team.lower():
                return None
            
            if home_team:
                match_data["home"] = home_team
            
            # Get odds from souligne span - use innerText/textContent for reliability
            souligne = home_cell.find_element(By.CLASS_NAME, "souligne")
            inner_text = souligne.get_attribute("innerText") or souligne.get_attribute("textContent") or souligne.text
            lines = inner_text.strip().split('\n')
            if len(lines) >= 2:
                if not home_team:
                    match_data["home"] = lines[0].strip()
                match_data["home_odds"] = parse_odds(lines[1].strip())
        except Exception as e:
            if idx <= 3:
                print(f"[DEBUG] Row {idx} home odds fail: {e}")
            pass
        
        # Extract team 2 and odds
        try:
            away_team = away_cell.get_attribute("descactivite")
            
            # Skip if this is a point spread bet
            if away_team and ('+' in away_team or '-' in away_team) and 'pt' in away_team.lower():
                return None
            
            if away_team:
                match_data["away"] = away_team
            
            souligne = away_cell.find_element(By.CLASS_NAME, "souligne")
            inner_text = souligne.get_attribute("innerText") or souligne.get_attribute("textContent") or souligne.text
            lines = inner_text.strip().split('\n')
            if len(lines) >= 2:
                if not away_team:
                    match_data["away"] = lines[0].strip()
                match_data["away_odds"] = parse_odds(lines[1].strip())
        except Exception as e:
            if idx <= 3:
                print(f"[DEBUG] Row {idx} away odds fail: {e}")
            pass
        
        # 2-way market - no draw
        match_data["draw_odds"] = None
        
        # Return if we have at least odds
        if "home_odds" in match_data and "away_odds" in match_data:
            return match_data
        else:
            # Debug why we're not returning data
            if idx <= 3:
                print(f"[DEBUG] Row {idx} missing odds: has_home_odds={'home_odds' in match_data}, has_away_odds={'away_odds' in match_data}")
                print(f"[DEBUG] Row {idx} data: {match_data}")
            return None
        
    except Exception as e:
        if idx <= 3:
            print(f"[DEBUG] Row {idx} extract exception: {e}")
        return None


def extract_from_cells(home_cell, draw_cell, away_cell, league_name: str, idx: int) -> Optional[Dict]:
    """
    Extract match data from MoJ 3-way selectable cells (Soccer)
    
    Based on HTML:
    <td class="gabarit4colonne1 colonneCentre selectable" descactivite="Morocco U20">
      <span class="souligne">Morocco U20<br>3.30</span>
    </td>
    """
    try:
        match_data = {
            "league": league_name,
        }
        
        # Extract home team and odds
        try:
            home_team = home_cell.get_attribute("descactivite")
            if home_team:
                match_data["home"] = home_team
            
            # Get odds from souligne span
            souligne = home_cell.find_element(By.CLASS_NAME, "souligne")
            lines = souligne.text.strip().split('\n')
            if len(lines) >= 2:
                if not home_team:
                    match_data["home"] = lines[0].strip()
                match_data["home_odds"] = parse_odds(lines[1].strip())
        except:
            pass
        
        # Extract draw odds
        try:
            souligne = draw_cell.find_element(By.CLASS_NAME, "souligne")
            lines = souligne.text.strip().split('\n')
            if len(lines) >= 2:
                match_data["draw_odds"] = parse_odds(lines[1].strip())
        except:
            pass
        
        # Extract away team and odds
        try:
            away_team = away_cell.get_attribute("descactivite")
            if away_team:
                match_data["away"] = away_team
            
            souligne = away_cell.find_element(By.CLASS_NAME, "souligne")
            lines = souligne.text.strip().split('\n')
            if len(lines) >= 2:
                if not away_team:
                    match_data["away"] = lines[0].strip()
                match_data["away_odds"] = parse_odds(lines[1].strip())
        except:
            pass
        
        # Return if we have at least odds
        if "home_odds" in match_data and "away_odds" in match_data:
            return match_data
        
        return None
        
    except Exception as e:
        return None


def extract_from_table_row(cells, league_name: str, idx: int) -> Optional[Dict]:
    """
    Extract match data from MoJ table row structure
    
    Based on HTML structure:
    <tr>
      <td>time</td>
      <td class="gabarit4colonne1">Home Team<br>odds</td>
      <td class="gabarit4colonne2">Tie<br>odds</td>
      <td class="gabarit4colonne3">Away Team<br>odds</td>
      <td>other bets</td>
    </tr>
    """
    try:
        if len(cells) < 4:
            return None
        
        # Skip rows that are just spacers
        if "heighter" in cells[0].get_attribute("class"):
            return None
        
        # Extract from cells
        match_data = {
            "league": league_name,
            "index": idx
        }
        
        # Cell 0: Time (optional)
        try:
            time_text = cells[0].text.strip().split('\n')[0]
            if time_text and ':' in time_text:
                match_data["match_time"] = time_text
        except:
            pass
        
        # Cell 1: Home team and odds (gabarit4colonne1)
        try:
            home_cell = cells[1]
            # Look for team name in descactivite attribute or souligne span
            home_team = home_cell.get_attribute("descactivite")
            if not home_team:
                spans = home_cell.find_elements(By.CLASS_NAME, "souligne")
                if spans:
                    lines = spans[0].text.strip().split('\n')
                    if len(lines) >= 2:
                        home_team = lines[0].strip()
                        home_odds = lines[1].strip()
                        match_data["home"] = home_team
                        match_data["home_odds"] = parse_odds(home_odds)
            else:
                match_data["home"] = home_team
                # Get odds from souligne span
                spans = home_cell.find_elements(By.CLASS_NAME, "souligne")
                if spans:
                    lines = spans[0].text.strip().split('\n')
                    if len(lines) >= 2:
                        match_data["home_odds"] = parse_odds(lines[1].strip())
        except Exception as e:
            print(f"[DEBUG] Error extracting home data: {e}")
        
        # Cell 2: Draw odds (gabarit4colonne2)
        try:
            draw_cell = cells[2]
            spans = draw_cell.find_elements(By.CLASS_NAME, "souligne")
            if spans:
                lines = spans[0].text.strip().split('\n')
                if len(lines) >= 2:
                    match_data["draw_odds"] = parse_odds(lines[1].strip())
        except Exception as e:
            print(f"[DEBUG] Error extracting draw data: {e}")
        
        # Cell 3: Away team and odds (gabarit4colonne3)
        try:
            away_cell = cells[3]
            away_team = away_cell.get_attribute("descactivite")
            if not away_team:
                spans = away_cell.find_elements(By.CLASS_NAME, "souligne")
                if spans:
                    lines = spans[0].text.strip().split('\n')
                    if len(lines) >= 2:
                        away_team = lines[0].strip()
                        away_odds = lines[1].strip()
                        match_data["away"] = away_team
                        match_data["away_odds"] = parse_odds(away_odds)
            else:
                match_data["away"] = away_team
                spans = away_cell.find_elements(By.CLASS_NAME, "souligne")
                if spans:
                    lines = spans[0].text.strip().split('\n')
                    if len(lines) >= 2:
                        match_data["away_odds"] = parse_odds(lines[1].strip())
        except Exception as e:
            print(f"[DEBUG] Error extracting away data: {e}")
        
        # Only return if we got at least team names or odds
        if "home" in match_data or "home_odds" in match_data:
            return match_data
        
        return None
        
    except Exception as e:
        print(f"[DEBUG] Error in extract_from_table_row: {e}")
        return None


def extract_match_data(element, league_name: str, idx: int) -> Optional[Dict]:
    """
    Extract match data from a single match element
    
    Args:
        element: Selenium WebElement containing match data
        league_name: Name of the league
        idx: Match index for debugging
    
    Returns:
        Dictionary with match data or None if extraction fails
    """
    try:
        # Get all text content
        text = element.text
        
        if not text or len(text) < 10:
            return None
        
        # Check if this is a MoJ table row structure
        try:
            cells = element.find_elements(By.TAG_NAME, "td")
            if len(cells) >= 4:  # Should have time, home, draw, away columns
                return extract_from_table_row(cells, league_name, idx)
        except:
            pass  # Fall back to generic extraction
        
        # Try to find team names
        # Common patterns: "Team A vs Team B", "Team A - Team B"
        team_selectors = [
            ".team-name",
            ".participant",
            "[class*='team']",
            "[class*='participant']",
            "span[class*='name']"
        ]
        
        teams = []
        for selector in team_selectors:
            try:
                team_elements = element.find_elements(By.CSS_SELECTOR, selector)
                teams = [t.text.strip() for t in team_elements if t.text.strip()]
                if len(teams) >= 2:
                    break
            except:
                continue
        
        # Try to find odds
        odds_selectors = [
            ".odds",
            ".odd-value",
            "[class*='odds']",
            "[class*='odd']",
            "button[class*='odd']",
            ".bet-button"
        ]
        
        odds = []
        for selector in odds_selectors:
            try:
                odd_elements = element.find_elements(By.CSS_SELECTOR, selector)
                odds = [o.text.strip() for o in odd_elements if o.text.strip() and is_valid_odds(o.text.strip())]
                if len(odds) >= 3:  # Need at least home, draw, away
                    break
            except:
                continue
        
        # Try to find datetime
        datetime_selectors = [
            ".match-time",
            ".event-time",
            "[class*='time']",
            "[class*='date']",
            "time"
        ]
        
        match_datetime = None
        for selector in datetime_selectors:
            try:
                time_elem = element.find_element(By.CSS_SELECTOR, selector)
                match_datetime = time_elem.text.strip()
                if match_datetime:
                    break
            except:
                continue
        
        # Build match data
        match_data = {
            "league": league_name,
            "raw_text": text,
            "index": idx
        }
        
        if len(teams) >= 2:
            match_data["home"] = teams[0]
            match_data["away"] = teams[1]
        
        if len(odds) >= 3:
            match_data["home_odds"] = parse_odds(odds[0])
            match_data["draw_odds"] = parse_odds(odds[1])
            match_data["away_odds"] = parse_odds(odds[2])
        elif len(odds) >= 2:  # No draw (e.g., US sports)
            match_data["home_odds"] = parse_odds(odds[0])
            match_data["away_odds"] = parse_odds(odds[1])
        
        if match_datetime:
            match_data["match_datetime"] = match_datetime
        
        # Only return if we got at least team names OR odds
        if "home" in match_data or "home_odds" in match_data:
            return match_data
        
        return None
        
    except Exception as e:
        print(f"[DEBUG] Error extracting match {idx}: {e}")
        return None


def is_valid_odds(text: str) -> bool:
    """Check if text looks like valid odds (decimal format)"""
    try:
        odds_value = float(text)
        return 1.0 <= odds_value <= 100.0
    except:
        return False


def parse_odds(text: str) -> Optional[float]:
    """Parse odds text to float"""
    try:
        return float(text)
    except:
        return None


def normalize_to_dataframe(matches: List[Dict]) -> pd.DataFrame:
    """
    Convert raw match data to standardized DataFrame
    
    Args:
        matches: List of match dictionaries
    
    Returns:
        DataFrame with standardized columns
    """
    if not matches:
        return pd.DataFrame()
    
    df = pd.DataFrame(matches)
    
    # Required columns for pipeline
    required_cols = ["league", "match_datetime_utc", "home", "away", "home_odds", "draw_odds", "away_odds"]
    
    # Add missing columns
    for col in required_cols:
        if col not in df.columns:
            if col == "match_datetime_utc":
                df[col] = pd.NaT
            elif col in ["home_odds", "draw_odds", "away_odds"]:
                df[col] = None
            else:
                df[col] = ""
    
    # Select and reorder columns
    df = df[required_cols]
    
    # Drop rows with no odds data
    df = df.dropna(subset=["home_odds"], how="all")
    
    # Remove duplicate matches - keep only standard 3-way moneyline (1X2)
    df = deduplicate_matches(df)
    
    return df


def deduplicate_matches(df: pd.DataFrame) -> pd.DataFrame:
    """
    Remove duplicate matches and keep only standard 3-way moneyline (1X2) bets.
    
    MoJ often shows the same match with different bet types (e.g., "To Qualify", "Double Chance").
    We filter these out by:
    1. Identifying duplicates by home/away team names
    2. Preferring matches with reasonable draw odds (2.5-6.0 range)
    3. If multiple standard matches exist, keep the first one
    
    Args:
        df: DataFrame with match data
    
    Returns:
        Deduplicated DataFrame
    """
    if df.empty:
        return df
    
    # Create match identifier
    df['match_id'] = df['league'].astype(str) + '|' + df['home'].astype(str) + '|' + df['away'].astype(str)
    
    # Score each row based on how "standard" the odds look
    def score_odds(row):
        """Higher score = more likely to be standard 1X2 moneyline"""
        score = 0
        try:
            draw = float(row['draw_odds']) if pd.notna(row['draw_odds']) else None
            home = float(row['home_odds']) if pd.notna(row['home_odds']) else None
            away = float(row['away_odds']) if pd.notna(row['away_odds']) else None
            
            # Standard 3-way moneyline usually has draw odds between 2.5 and 6.0
            if draw and 2.5 <= draw <= 6.0:
                score += 10
            elif draw and draw < 2.5:  # Suspiciously low draw odds (likely not standard 1X2)
                score -= 5
            
            # All three odds should be present for standard 1X2
            if home and draw and away:
                score += 5
            
            # Odds should be reasonable (not extreme)
            if home and 1.2 <= home <= 15.0:
                score += 1
            if away and 1.2 <= away <= 15.0:
                score += 1
                
        except (ValueError, TypeError):
            pass
        
        return score
    
    df['odds_score'] = df.apply(score_odds, axis=1)
    
    # Keep only the row with highest score for each match_id
    df = df.sort_values('odds_score', ascending=False).drop_duplicates(subset='match_id', keep='first')
    
    # Drop temporary columns
    df = df.drop(columns=['match_id', 'odds_score'])
    
    duplicates_removed = len(df) - len(df)
    if duplicates_removed > 0:
        print(f"[INFO] Removed {duplicates_removed} duplicate/alternate bet types")
    
    return df


def load_Basketball_league(league_name: str, tz_local: str = "America/Toronto", headless: bool = False) -> pd.DataFrame:
    """
    Main function to load odds for a Basketball league using Selenium
    Public API used by compare_driver_Basketball.py
    
    Args:
        league_name: Name of the league (must be in LEAGUE_URLS)
        tz_local: Timezone (unused, kept for compatibility with compare_driver)
        headless: Run browser in background (Note: MoJ blocks headless browsers, so default is False)
    
    Returns:
        DataFrame with odds data
    """
    global LEAGUE_URLS
    
    # Auto-discover leagues if LEAGUE_URLS is empty
    if not LEAGUE_URLS:
        print("[INFO] No leagues configured, auto-discovering...")
        LEAGUE_URLS = discover_Basketball_leagues(headless=headless)
    
    if league_name not in LEAGUE_URLS:
        print(f"[ERROR] League '{league_name}' not found in LEAGUE_URLS")
        print(f"\n[INFO] Available leagues ({len(LEAGUE_URLS)}):")
        for idx, name in enumerate(LEAGUE_URLS.keys(), 1):
            print(f"  {idx}. {name}")
        
        # Try fuzzy match
        print(f"\n[HINT] Try using --all to get all leagues at once:")
        print(f"  python fetch_moj_Basketball.py --all")
        return pd.DataFrame()
    
    driver = None
    try:
        print(f"\n{'='*60}")
        print(f"FETCHING MoJ ODDS (SELENIUM)")
        print(f"League: {league_name}")
        print(f"{'='*60}")
        
        # Create driver
        print("[INFO] Starting Chrome browser...")
        driver = create_driver(headless=headless)
        
        # Scrape odds
        league_url = LEAGUE_URLS[league_name]
        matches = scrape_moj_odds(driver, league_url, league_name)
        
        # Convert to DataFrame
        df = normalize_to_dataframe(matches)
        
        if df.empty:
            print("[WARNING] No data extracted. Check the HTML file and update CSS selectors.")
        else:
            print(f"[SUCCESS] Returning {len(df)} matches")
        
        return df
        
    except Exception as e:
        print(f"[ERROR] Failed to fetch odds: {e}")
        import traceback
        traceback.print_exc()
        return pd.DataFrame()
        
    finally:
        if driver:
            print("[INFO] Closing browser...")
            driver.quit()


def scrape_moj_spreads(driver: webdriver.Chrome, league_url: str, league_name: str) -> List[Dict]:
    """
    Scrape SPREAD odds data from MoJ website for basketball.
    Targets "Match winner with spread" section (expandableid="1004")
    
    Args:
        driver: Selenium WebDriver instance
        league_url: URL of the league page
        league_name: Name of the league
    
    Returns:
        List of spread bet dictionaries
    """
    print(f"\n[INFO] Loading spreads from: {league_url}")
    driver.get(league_url)
    
    # Accept cookies if needed
    try:
        cookie_button = WebDriverWait(driver, 3).until(
            EC.element_to_be_clickable((By.ID, "didomi-notice-agree-button"))
        )
        cookie_button.click()
        time.sleep(0.5)
    except:
        pass
    
    # Expand "Match winner with spread" section
    try:
        time.sleep(1)
        expand_buttons = driver.find_elements(By.CSS_SELECTOR, "img[name='Match winner with spread']")
        if expand_buttons:
            for btn in expand_buttons:
                try:
                    btn.click()
                    print("[INFO] Expanded 'Match winner with spread' section")
                    time.sleep(1)
                except:
                    pass
    except:
        print("[INFO] Could not find spread section")
    
    # Progressive scrolling to trigger ALL lazy loading
    print("[INFO] Progressive scrolling to load all spread bets...")
    last_height = driver.execute_script("return document.body.scrollHeight")
    scroll_attempts = 0
    max_scroll_attempts = 10
    
    while scroll_attempts < max_scroll_attempts:
        # Scroll down in steps (25%, 50%, 75%, 100%)
        for position in [0.25, 0.5, 0.75, 1.0]:
            scroll_to = int(last_height * position)
            driver.execute_script(f"window.scrollTo(0, {scroll_to});")
            time.sleep(0.5)
        
        # Wait for new content to load
        time.sleep(1.5)
        
        # Check if page height changed (new content loaded)
        new_height = driver.execute_script("return document.body.scrollHeight")
        if new_height == last_height:
            # No new content loaded, we're done
            print(f"[INFO] Finished scrolling after {scroll_attempts + 1} attempts")
            break
        
        last_height = new_height
        scroll_attempts += 1
    
    # Final scroll to top to ensure everything is in view
    driver.execute_script("window.scrollTo(0, 0);")
    time.sleep(0.5)
    
    # Wait for spread elements
    try:
        WebDriverWait(driver, 10).until(
            EC.presence_of_element_located((By.CSS_SELECTOR, "td.gabarit1colonne1.selectable span.souligne"))
        )
    except TimeoutException:
        print("[WARNING] Timeout waiting for spread elements")
        return []
    
    matches = []
    
    # Get spread cells from expandableid="1004" (spread section)
    try:
        spread_section = driver.find_element(By.CSS_SELECTOR, "div[expandableid='1004']")
        home_cells = spread_section.find_elements(By.CSS_SELECTOR, "td.gabarit1colonne1.selectable")
        print(f"[INFO] Found {len(home_cells)} potential spread bets in expandableid=1004")
    except:
        home_cells = []
    
    if not home_cells:
        print("[WARNING] No spread data found")
        return []
    
    # Extract spread bets
    for idx, home_cell in enumerate(home_cells, 1):
        try:
            parent = home_cell.find_element(By.XPATH, "..")
            away_cell = parent.find_element(By.CSS_SELECTOR, "td.gabarit1colonne2.selectable")
            
            if not (home_cell and away_cell):
                continue
            
            # Extract data
            match_data = extract_spread_from_cells(home_cell, away_cell, league_name, idx)
            if match_data:
                matches.append(match_data)
                if len(matches) % 10 == 0:
                    print(f"[PROGRESS] Extracted {len(matches)} spread bets...")
        except Exception:
            continue
    
    print(f"[SUCCESS] Extracted {len(matches)} spread bets from {league_name}")
    return matches

def extract_spread_from_cells(home_cell, away_cell, league_name: str, idx: int) -> Optional[Dict]:
    """
    Extract SPREAD bet data from MoJ cells.
    
    Format: "Team Name +/-X.X pt(s)"
    Example: "Anadolu Efes S.K. +7,5 pt(s)" with odds 1.70
    """
    try:
        match_data = {"league": league_name}
        
        # Extract home team with spread
        home_desc = home_cell.get_attribute("descactivite")
        if not home_desc or 'pt' not in home_desc.lower():
            return None
        
        # Parse team name and handicap from "Team +/-X.X pt(s)"
        # Example: "Anadolu Efes S.K. +7,5 pt(s)"
        import re
        match = re.match(r'(.+?)\s+([\+\-][\d,\.]+)\s+pt', home_desc, re.I)
        if match:
            home_team = match.group(1).strip()
            home_handicap_str = match.group(2).replace(',', '.')
            home_handicap = float(home_handicap_str)
            match_data["home"] = home_team
            match_data["home_handicap"] = home_handicap
        else:
            return None
        
        # Get home spread odds
        try:
            souligne = home_cell.find_element(By.CLASS_NAME, "souligne")
            inner_text = souligne.get_attribute("innerText") or souligne.get_attribute("textContent") or souligne.text
            lines = inner_text.strip().split('\n')
            if len(lines) >= 2:
                match_data["home_spread_odds"] = parse_odds(lines[1].strip())
        except:
            return None
        
        # Extract away team with spread
        away_desc = away_cell.get_attribute("descactivite")
        if not away_desc or 'pt' not in away_desc.lower():
            return None
        
        match = re.match(r'(.+?)\s+([\+\-][\d,\.]+)\s+pt', away_desc, re.I)
        if match:
            away_team = match.group(1).strip()
            away_handicap_str = match.group(2).replace(',', '.')
            away_handicap = float(away_handicap_str)
            match_data["away"] = away_team
            match_data["away_handicap"] = away_handicap
        else:
            return None
        
        # Get away spread odds
        try:
            souligne = away_cell.find_element(By.CLASS_NAME, "souligne")
            inner_text = souligne.get_attribute("innerText") or souligne.get_attribute("textContent") or souligne.text
            lines = inner_text.strip().split('\n')
            if len(lines) >= 2:
                match_data["away_spread_odds"] = parse_odds(lines[1].strip())
        except:
            return None
        
        # Verify handicaps are opposite (e.g., +7.5 and -7.5)
        if "home_handicap" in match_data and "away_handicap" in match_data:
            if abs(match_data["home_handicap"] + match_data["away_handicap"]) < 0.1:
                # Use absolute handicap value
                match_data["handicap"] = abs(match_data["home_handicap"])
                return match_data
        
        return None
        
    except Exception as e:
        return None

def load_all_basketball_leagues(headless: bool = False) -> pd.DataFrame:
    """
    Load odds from ALL available Basketball leagues and save to ONE CSV file
    Uses ONE browser instance for all leagues (much faster)
    
    Args:
        headless: Run browser in background (Note: MoJ blocks headless browsers, so default is False)
    
    Returns:
        DataFrame with odds from all leagues combined
    """
    global LEAGUE_URLS
    
    # Discover leagues if not already done
    if not LEAGUE_URLS:
        print("[INFO] Discovering available leagues...")
        LEAGUE_URLS = discover_Basketball_leagues(headless=headless)
    
    if not LEAGUE_URLS:
        print("[ERROR] No leagues found")
        return pd.DataFrame()
    
    print(f"\n{'='*60}")
    print(f"FETCHING ALL LEAGUES ({len(LEAGUE_URLS)} total)")
    print(f"{'='*60}")
    
    all_matches = []
    leagues_with_data = 0
    driver = None
    
    try:
        # Create ONE browser instance for all leagues
        print("[INFO] Starting browser (reusing for all leagues)...")
        driver = create_driver(headless=headless)
        
        for idx, (league_name, league_url) in enumerate(LEAGUE_URLS.items(), 1):
            print(f"\n[{idx}/{len(LEAGUE_URLS)}] Processing: {league_name}")
            
            try:
                # Scrape using the shared driver
                matches = scrape_moj_odds(driver, league_url, league_name)
                
                if matches:
                    # Convert to DataFrame
                    df = normalize_to_dataframe(matches)
                    
                    if not df.empty:
                        all_matches.append(df)
                        leagues_with_data += 1
                        print(f"[SUCCESS] Got {len(df)} matches from {league_name}")
                    else:
                        print(f"[SKIP] No data from {league_name}")
                else:
                    print(f"[SKIP] No matches from {league_name}")
                    
            except Exception as e:
                print(f"[ERROR] Failed to fetch {league_name}: {e}")
                continue
        
        if all_matches:
            combined_df = pd.concat(all_matches, ignore_index=True)
            print(f"\n{'='*60}")
            print(f"[SUCCESS] Combined {len(combined_df)} matches from {leagues_with_data} leagues")
            print(f"{'='*60}")
            
            # Save ONE CSV file with all leagues (overwrites previous file)
            csv_filename = "moj_all_leagues.csv"
            csv_path = BASKETBALL_DATA_DIR / csv_filename
            combined_df.to_csv(csv_path, index=False, encoding='utf-8')
            print(f"\n[SAVED] {csv_filename}")
            print(f"[LOCATION] {csv_path}")
            print(f"[TOTAL] {len(combined_df)} matches from {leagues_with_data} leagues")
            
            # Add timestamp to output for reference
            timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            print(f"[SCRAPED AT] {timestamp}")
            
            return combined_df
        else:
            print("\n[ERROR] No data from any league")
            return pd.DataFrame()
            
    finally:
        if driver:
            print("\n[INFO] Closing browser...")
            driver.quit()


def load_all_basketball_spreads(headless: bool = False) -> pd.DataFrame:
    """
    Load SPREAD bets from ALL available basketball leagues
    
    Args:
        headless: Run browser in background
    
    Returns:
        DataFrame with spread bets from all leagues combined
    """
    global LEAGUE_URLS
    
    # Discover leagues if not already done
    if not LEAGUE_URLS:
        print("[INFO] Discovering available leagues...")
        LEAGUE_URLS = discover_Basketball_leagues(headless=headless)
    
    if not LEAGUE_URLS:
        print("[ERROR] No leagues found")
        return pd.DataFrame()
    
    print(f"\n{'='*60}")
    print(f"FETCHING SPREAD BETS FROM ALL LEAGUES ({len(LEAGUE_URLS)} total)")
    print(f"{'='*60}")
    
    all_spreads = []
    leagues_with_data = 0
    driver = None
    
    try:
        print("[INFO] Starting browser (reusing for all leagues)...")
        driver = create_driver(headless=headless)
        
        for idx, (league_name, league_url) in enumerate(LEAGUE_URLS.items(), 1):
            print(f"\n[{idx}/{len(LEAGUE_URLS)}] Processing spreads for: {league_name}")
            
            try:
                matches = scrape_moj_spreads(driver, league_url, league_name)
                
                if matches:
                    # Convert to DataFrame
                    df = pd.DataFrame(matches)
                    
                    # Required columns for spread comparison
                    required_cols = ["league", "home", "away", "handicap", "home_spread_odds", "away_spread_odds"]
                    
                    # Add missing columns
                    for col in required_cols:
                        if col not in df.columns:
                            df[col] = None
                    
                    # Select columns
                    df = df[required_cols]
                    
                    # Drop rows without complete data
                    df = df.dropna(subset=["handicap", "home_spread_odds", "away_spread_odds"])
                    
                    if not df.empty:
                        all_spreads.append(df)
                        leagues_with_data += 1
                        print(f"[SUCCESS] Got {len(df)} spread bets from {league_name}")
                    else:
                        print(f"[SKIP] No valid spread data from {league_name}")
                else:
                    print(f"[SKIP] No spread bets from {league_name}")
                    
            except Exception as e:
                print(f"[ERROR] Failed to fetch spreads for {league_name}: {e}")
                continue
        
        if all_spreads:
            combined_df = pd.concat(all_spreads, ignore_index=True)
            print(f"\n{'='*60}")
            print(f"[SUCCESS] Combined {len(combined_df)} spread bets from {leagues_with_data} leagues")
            print(f"{'='*60}")
            
            # Save to CSV
            csv_filename = "moj_all_spreads.csv"
            csv_path = BASKETBALL_DATA_DIR / csv_filename
            combined_df.to_csv(csv_path, index=False, encoding='utf-8')
            print(f"\n[SAVED] {csv_filename}")
            print(f"[LOCATION] {csv_path}")
            print(f"[TOTAL] {len(combined_df)} spread bets from {leagues_with_data} leagues")
            
            return combined_df
        else:
            print("\n[ERROR] No spread data from any league")
            return pd.DataFrame()
            
    finally:
        if driver:
            print("\n[INFO] Closing browser...")
            driver.quit()

if __name__ == "__main__":
    import sys
    
    if len(sys.argv) > 1 and sys.argv[1] == "--discover":
        # Discover available leagues
        leagues = discover_Basketball_leagues(headless=False)
        print("\n" + "="*60)
        print("DISCOVERED LEAGUES")
        print("="*60)
        for name, url in leagues.items():
            print(f"{name}: {url}")
        
        print("\n[INFO] Leagues will be auto-used when running scraper")
    
    elif len(sys.argv) > 1 and sys.argv[1] == "--spreads":
        # Scrape spread bets only
        print("MoJ Basketball Spreads Scraper")
        print("="*60)
        df = load_all_basketball_spreads(headless=False)
        
        if not df.empty:
            print(f"\n[TOTAL] Fetched {len(df)} spread bets from all leagues")
            print("\nFirst 10 rows:")
            print(df.head(10).to_string())
        else:
            print("\n[ERROR] No spread data fetched")
    
    elif len(sys.argv) > 1 and sys.argv[1] == "--all":
        # Scrape all available leagues
        df = load_all_basketball_leagues(headless=False)
        
        if not df.empty:
            print(f"\n[TOTAL] Fetched {len(df)} matches from all leagues")
            print("\nFirst 10 rows:")
            print(df.head(10).to_string())
        else:
            print("\n[ERROR] No data fetched from any league")
    
    else:
        # Default: Auto-discover and scrape all leagues
        print("MoJ Basketball Scraper")
        print("="*60)
        print("\nUsage:")
        print("  python fetch_moj_Basketball.py              # Auto-scrape moneyline (default)")
        print("  python fetch_moj_Basketball.py --discover   # Only discover leagues")
        print("  python fetch_moj_Basketball.py --all        # Scrape moneyline")
        print("  python fetch_moj_Basketball.py --spreads    # Scrape spread bets")
        print()
        
        # Automatically scrape all leagues
        df = load_all_basketball_leagues(headless=False)
        
        if not df.empty:
            print(f"\n[TOTAL] Fetched {len(df)} matches from all leagues")
            print("\nFirst 10 rows:")
            print(df.head(10).to_string())
        else:
            print("\n[ERROR] No data fetched from any league")


