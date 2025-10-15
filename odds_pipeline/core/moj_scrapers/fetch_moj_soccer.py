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
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, NoSuchElementException

try:
    from .utils import (
        create_driver,
        ensure_absolute_url,
        load_cache,
        parse_match_count,
        persist_cookies,
        prime_cookies,
        save_cache,
    )
except ImportError:  # pragma: no cover - direct script execution
    import sys
    from pathlib import Path

    sys.path.append(str(Path(__file__).resolve().parent))
    from utils import (
        create_driver,
        ensure_absolute_url,
        load_cache,
        parse_match_count,
        persist_cookies,
        prime_cookies,
        save_cache,
    )


# Base URL for soccer betting
SOCCER_BASE_URL = "https://miseojeu.lotoquebec.com/en/betting-offer/soccer"
SOCCER_BASE_DOMAIN = "https://miseojeu.lotoquebec.com"

# League URL mappings (cached to avoid repeated discovery)
LEAGUE_CACHE_NAME = "soccer_leagues"
COOKIE_CACHE_KEY = "soccer"
LEAGUE_URLS = load_cache(LEAGUE_CACHE_NAME, max_age_hours=12) or {}

# Directory for saving soccer data
SOCCER_DATA_DIR = Path(__file__).parent.parent.parent / "sports_data" / "soccer"
SOCCER_DATA_DIR.mkdir(parents=True, exist_ok=True)

COLLECT_MATCHES_JS = """
const results = [];
const homeCells = document.querySelectorAll('td.gabarit4colonne1.selectable');

const readCell = (cell) => {
    if (!cell) return { name: '', odds: '' };
    const span = cell.querySelector('span.souligne');
    const lines = span
        ? span.textContent
              .split('\\n')
              .map((text) => text.trim())
              .filter(Boolean)
        : [];
    let name = cell.getAttribute('descactivite') || '';
    if (!name && lines.length > 0) {
        name = lines[0];
    }
    const odds = lines.length > 1 ? lines[1] : '';
    return { name, odds };
};

homeCells.forEach((homeCell) => {
    const row = homeCell.closest('tr');
    if (!row) {
        return;
    }
    const drawCell = row.querySelector('td.gabarit4colonne2.selectable');
    const awayCell = row.querySelector('td.gabarit4colonne3.selectable');
    if (!drawCell || !awayCell) {
        return;
    }

    const homeInfo = readCell(homeCell);
    const drawInfo = readCell(drawCell);
    const awayInfo = readCell(awayCell);

    const timeCell = row.querySelector('td.colonneHeureAvecIcones');
    const record = {
        home: homeInfo.name || '',
        away: awayInfo.name || '',
        drawLabel: drawInfo.name || '',
        homeOdds: homeInfo.odds || '',
        drawOdds: drawInfo.odds || '',
        awayOdds: awayInfo.odds || '',
        timeText: timeCell ? timeCell.textContent.trim() : '',
    };

    let cursor = row.previousElementSibling;
    while (cursor) {
        const dateDiv = cursor.querySelector('.titreDate');
        if (dateDiv) {
            record.dateText = dateDiv.textContent.trim();
            break;
        }
        cursor = cursor.previousElementSibling;
    }

    results.push(record);
});

return results;
"""


def discover_soccer_leagues(headless: bool = True, force_refresh: bool = False) -> dict:
    """
    Scan MoJ website to discover all available soccer leagues
    
    Args:
        headless: Run browser in background
    
    Returns:
        Dictionary mapping league names to URLs
    """
    global LEAGUE_URLS

    if not force_refresh and LEAGUE_URLS:
        return LEAGUE_URLS.copy()

    driver = None
    try:
        print(f"\n{'='*60}")
        print("DISCOVERING SOCCER LEAGUES")
        print(f"{'='*60}")
        
        driver = create_driver(headless=headless)
        prime_cookies(driver, SOCCER_BASE_URL, COOKIE_CACHE_KEY)
        
        print(f"\n[INFO] Loading: {SOCCER_BASE_URL}")
        driver.get(SOCCER_BASE_URL)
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
        
        # Click the Soccer menu to expand it
        try:
            print("[INFO] Clicking Soccer menu to expand leagues...")
            
            # Try multiple methods to find and click the Soccer menu
            clicked = False
            
            # Method 1: By onclick attribute
            try:
                soccer_link = driver.find_element(By.CSS_SELECTOR, "a[onclick*='ouvrirActivite(49)']")
                soccer_link.click()
                clicked = True
            except:
                pass
            
            # Method 2: By span text containing "Soccer"
            if not clicked:
                try:
                    spans = driver.find_elements(By.TAG_NAME, "span")
                    for span in spans:
                        if span.get_attribute("id") and "nomActivite-49" in span.get_attribute("id"):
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
                    print("[INFO] Soccer menu expanded")
                except TimeoutException:
                    print("[WARNING] Menu may not have expanded properly")
            else:
                print("[WARNING] Could not find Soccer menu to click")
                
        except Exception as e:
            print(f"[WARNING] Error clicking Soccer menu: {e}")
        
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
                    raw_href = link.get_attribute("href") or ""
                    href = ensure_absolute_url(SOCCER_BASE_DOMAIN, raw_href)
                    if not href:
                        continue

                    link_text = (link.text or "").strip()
                    match_count = parse_match_count(link_text)
                    if match_count is not None and match_count <= 0:
                        continue
                    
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
                            
                            if league_name and league_name not in discovered_leagues:
                                discovered_leagues[league_name] = href
                                print(f"[FOUND] {league_name}")
                        except:
                            # Couldn't find parent, skip
                            pass
                    
                    # Case 2: Direct matches link (league name is in the same element)
                    elif href and "matches" in href.lower() and name and name != "Matches":
                        if name not in discovered_leagues:
                            discovered_leagues[name] = href
                            print(f"[FOUND] {name}")
                        
                except Exception:
                    # Skip items that don't match the expected structure
                    continue
            
            # Method 2: Fallback - look for any links with /soccer/ and /matches
            if not discovered_leagues:
                print("[INFO] Trying fallback method...")
                
                all_links = driver.find_elements(By.CSS_SELECTOR, "a[href*='/soccer/'][href*='/matches']")
                for link in all_links:
                    try:
                        raw_href = link.get_attribute("href") or ""
                        href = ensure_absolute_url(SOCCER_BASE_DOMAIN, raw_href)
                        text = (link.text or "").strip()
                        match_count = parse_match_count(text)
                        if match_count is not None and match_count <= 0:
                            continue
                        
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
            LEAGUE_URLS = dict(discovered_leagues)
            save_cache(LEAGUE_CACHE_NAME, LEAGUE_URLS)
        else:
            print("\n[INFO] No leagues auto-discovered, using default list")
            if not LEAGUE_URLS:
                LEAGUE_URLS = {}
        
        return LEAGUE_URLS.copy()
        
    except Exception as e:
        print(f"[ERROR] Failed to discover leagues: {e}")
        return LEAGUE_URLS.copy()
        
    finally:
        if driver:
            persist_cookies(driver, COOKIE_CACHE_KEY)
            driver.quit()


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
    
    # Ensure "Match winner - 3 way" section is expanded
    try:
        print("[INFO] Ensuring 'Match winner - 3 way' section is expanded...")
        
        # Try multiple methods to find and expand the Match Winner section
        expanded = False
        
        # Method 1: Look for expand/collapse button with specific name
        expand_buttons = driver.find_elements(By.CSS_SELECTOR, "img[name='Match winner - 3 way']")
        if expand_buttons:
            for btn in expand_buttons:
                try:
                    # Check if it's currently closed (arrow pointing right)
                    if "ferme" in btn.get_attribute("src") or "closed" in btn.get_attribute("src"):
                        btn.click()
                        print("[INFO] Expanded 'Match winner - 3 way' section via button")
                        time.sleep(1)
                        expanded = True
                        break
                    else:
                        print("[INFO] 'Match winner - 3 way' section already expanded")
                        expanded = True
                        break
                except Exception as e:
                    print(f"[WARNING] Could not click expand button: {e}")
        
        # Method 2: Look for any expandable section and try to expand it
        if not expanded:
            for expandable_id in ['1001', '1002', '1003', '1004']:
                try:
                    # Try both expandableid and expandid attributes
                    section = None
                    try:
                        section = driver.find_element(By.CSS_SELECTOR, f"div[expandableid='{expandable_id}']")
                    except:
                        try:
                            section = driver.find_element(By.CSS_SELECTOR, f"div[expandid='{expandable_id}']")
                        except:
                            continue
                    
                    if section:
                        # Look for expand button within this section
                        expand_btn = section.find_element(By.CSS_SELECTOR, "img")
                        if expand_btn:
                            expand_btn.click()
                            print(f"[INFO] Expanded section with expandableid/expandid='{expandable_id}'")
                            time.sleep(1)
                            expanded = True
                            break
                except:
                    continue
        
        if not expanded:
            print("[INFO] No expandable sections found or already expanded")
    except Exception as e:
        print(f"[WARNING] Error handling 'Match winner - 3 way' section: {e}")
    
    # Optimized scrolling: single scroll to trigger lazy loading
    try:
        # Scroll to bottom to trigger lazy loading
        driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
        # Wait for content to be present (smart wait instead of fixed sleep)
        WebDriverWait(driver, 8).until(
            EC.presence_of_element_located((By.CSS_SELECTOR, "td.gabarit4colonne1.selectable"))
        )
    except TimeoutException:
        print(f"[WARNING] Timeout waiting for match elements after scroll")
    except Exception as e:
        print(f"[WARNING] Scrolling failed: {e}")
    
    # Save page source for debugging (optional - uncomment if needed)
    # timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    # html_file = RAW_DIR / f"{league_name.replace(' ', '_')}_{timestamp}.html"
    # html_file.write_text(driver.page_source, encoding='utf-8')
    # print(f"[INFO] Saved HTML to: {html_file.name}")
    
    # Extract odds data
    matches = []
    
    # Find table rows with match data
    try:
        # Wait for odds elements to be present AND have text content
        try:
            WebDriverWait(driver, 15).until(
                EC.presence_of_element_located((By.CSS_SELECTOR, "td.gabarit4colonne1.selectable span.souligne"))
            )
            # No additional sleep needed - WebDriverWait already ensures elements are present
        except TimeoutException:
            print("[WARNING] Timeout waiting for match elements")
            return matches
        
        # Try fast path: extract all rows in one browser-side pass
        raw_rows = []
        try:
            raw_rows = driver.execute_script(COLLECT_MATCHES_JS)
        except Exception as exc:
            print(f"[DEBUG] JS extraction failed: {exc}")

        if raw_rows:
            for record in raw_rows:
                draw_label = (record.get("drawLabel") or "").strip()
                if draw_label and not looks_like_draw_label(draw_label):
                    # Skip alternative markets (e.g., double chance, qualifiers)
                    continue

                match_data = {"league": league_name}

                home_name = (record.get("home") or "").strip()
                away_name = (record.get("away") or "").strip()
                if home_name:
                    match_data["home"] = home_name
                if away_name:
                    match_data["away"] = away_name

                home_odds = parse_odds(record.get("homeOdds"))
                draw_odds = parse_odds(record.get("drawOdds"))
                away_odds = parse_odds(record.get("awayOdds"))

                if home_odds is not None:
                    match_data["home_odds"] = home_odds
                if draw_odds is not None:
                    match_data["draw_odds"] = draw_odds
                if away_odds is not None:
                    match_data["away_odds"] = away_odds

                date_text = record.get("dateText")
                time_text = record.get("timeText")
                if date_text and time_text:
                    try:
                        datetime_str = f"{date_text} {time_text.split('\\n')[0]}"
                        match_data["match_datetime_utc"] = pd.to_datetime(datetime_str, errors="coerce")
                    except Exception:
                        pass

                if "home_odds" in match_data and "away_odds" in match_data:
                    matches.append(match_data)

            if matches:
                print(f"[SUCCESS] Extracted {len(matches)} matches from {league_name}")
                return matches

        # Look for HOME team cells (gabarit4colonne1) which are the first cell of each Match Winner bet
        # This specifically targets 1X2 (Home/Draw/Away) betting markets only
        # Try to find cells specifically within the "Match winner - 3 way" section first
        home_cells = []
        try:
            # Look for cells within the "Match winner - 3 way" expandable section
            # Try multiple possible expandableid values
            match_winner_section = None
            for expandable_id in ['1001', '1002', '1003', '1004']:
                try:
                    # Try both expandableid and expandid attributes
                    try:
                        match_winner_section = driver.find_element(By.CSS_SELECTOR, f"div[expandableid='{expandable_id}']")
                        print(f"[INFO] Found Match Winner section with expandableid='{expandable_id}'")
                        break
                    except:
                        try:
                            match_winner_section = driver.find_element(By.CSS_SELECTOR, f"div[expandid='{expandable_id}']")
                            print(f"[INFO] Found Match Winner section with expandid='{expandable_id}'")
                            break
                        except:
                            continue
                except:
                    continue
            
            if match_winner_section:
                home_cells = match_winner_section.find_elements(By.CSS_SELECTOR, "td.gabarit4colonne1.selectable")
                print(f"[INFO] Found {len(home_cells)} Match Winner bets in 'Match winner - 3 way' section")
            else:
                print("[WARNING] Could not find Match Winner section, trying fallback method")
                raise Exception("No Match Winner section found")
        except:
            # Fallback: look for all gabarit4colonne1 cells
            home_cells = driver.find_elements(By.CSS_SELECTOR, "td.gabarit4colonne1.selectable")
            print(f"[INFO] Found {len(home_cells)} potential Match Winner bets (fallback method)")
        
        if not home_cells:
            print("[WARNING] No match data found on page")
            return matches
        
        # For each home cell, find its draw and away siblings
        for idx, home_cell in enumerate(home_cells, 1):
            try:
                # Get the parent row
                parent = home_cell.find_element(By.XPATH, "..")
                
                # Find draw (gabarit4colonne2) and away (gabarit4colonne3) cells in same row
                draw_cell = parent.find_element(By.CSS_SELECTOR, "td.gabarit4colonne2.selectable")
                away_cell = parent.find_element(By.CSS_SELECTOR, "td.gabarit4colonne3.selectable")
                
                # Validate this is a Match Winner bet (should have all three: home, draw, away)
                if not (home_cell and draw_cell and away_cell):
                    print(f"[DEBUG] Skipping row {idx}: Missing Match Winner structure")
                    continue
                
                # Additional validation: check if cells contain team names and odds
                home_text = home_cell.text.strip()
                draw_text = draw_cell.text.strip()
                away_text = away_cell.text.strip()
                
                if not (home_text and draw_text and away_text):
                    print(f"[DEBUG] Skipping row {idx}: Empty Match Winner cells")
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
                
                # Extract match data
                match_data = extract_from_cells(home_cell, draw_cell, away_cell, league_name, idx)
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
            except Exception as e:
                # Skip this match if we can't find all three cells
                continue
        
        print(f"[SUCCESS] Extracted {len(matches)} matches from {league_name}")
        return matches
        
    except Exception as e:
        print(f"[ERROR] Failed to find match data: {e}")
        return matches


def extract_from_cells(home_cell, draw_cell, away_cell, league_name: str, idx: int) -> Optional[Dict]:
    """
    Extract match data from MoJ selectable cells
    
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
        draw_label = ""
        draw_lines = []
        try:
            draw_label = draw_cell.get_attribute("descactivite") or ""
        except:
            pass
        try:
            souligne = draw_cell.find_element(By.CLASS_NAME, "souligne")
            draw_lines = souligne.text.strip().split('\n')
            if not draw_label and draw_lines:
                draw_label = draw_lines[0].strip()
        except:
            draw_lines = []
        if draw_label and not looks_like_draw_label(draw_label):
            return None
        if len(draw_lines) >= 2:
            match_data["draw_odds"] = parse_odds(draw_lines[1].strip())
        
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
            draw_label = draw_cell.get_attribute("descactivite") or ""
            spans = draw_cell.find_elements(By.CLASS_NAME, "souligne")
            if spans:
                lines = spans[0].text.strip().split('\n')
                if not draw_label and lines:
                    draw_label = lines[0].strip()
                if draw_label and not looks_like_draw_label(draw_label):
                    return None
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


DRAW_LABEL_KEYWORDS = (
    "tie",
    "draw",
    "match nul",
    "match nul.",
    "égalité",
    "egalite",
    "empate",
    "nul",
)


def looks_like_draw_label(text: str) -> bool:
    """Return True when the label corresponds to a 1X2 draw outcome."""
    if not text:
        return False
    normalized = text.strip().lower()
    if not normalized:
        return False
    return any(keyword in normalized for keyword in DRAW_LABEL_KEYWORDS)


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
            
            # All three odds should be present for standard 1X2
            if home and draw and away:
                score += 10
            
            # Reward draw odds that look like full-time 1X2 (bigger = more likely moneyline)
            if draw:
                score += min(draw, 10.0)
                if draw < 2.2:
                    # Ultra-low draws usually belong to alternative markets (e.g., double chance)
                    score -= 5
            
            # Odds should be reasonable (allowing heavy favourites)
            if home and 1.0 <= home <= 25.0:
                score += 1
            if away and 1.0 <= away <= 25.0:
                score += 1
            
            # Slight bonus for heavy favourites (often paired with large draw odds)
            if home and home < 1.25:
                score += 1
            if away and away < 1.25:
                score += 1
                
        except (ValueError, TypeError):
            pass
        
        return score
    
    df['odds_score'] = df.apply(score_odds, axis=1)
    
    # Keep only the row with highest score for each match_id
    df = (
        df.sort_values(['odds_score', 'draw_odds'], ascending=[False, False])
        .drop_duplicates(subset='match_id', keep='first')
    )
    
    # Drop temporary columns
    df = df.drop(columns=['match_id', 'odds_score'])
    
    duplicates_removed = len(df) - len(df)
    if duplicates_removed > 0:
        print(f"[INFO] Removed {duplicates_removed} duplicate/alternate bet types")
    
    return df


def load_soccer_league(league_name: str, tz_local: str = "America/Toronto", headless: bool = True) -> pd.DataFrame:
    """
    Main function to load odds for a soccer league using Selenium
    Public API used by compare_driver_soccer.py
    
    Args:
        league_name: Name of the league (must be in LEAGUE_URLS)
        tz_local: Timezone (unused, kept for compatibility with compare_driver)
        headless: Run browser in background (MoJ-compatible headless by default)
    
    Returns:
        DataFrame with odds data
    """
    global LEAGUE_URLS
    
    # Auto-discover leagues if LEAGUE_URLS is empty
    if not LEAGUE_URLS:
        print("[INFO] No leagues configured, auto-discovering...")
        LEAGUE_URLS = discover_soccer_leagues(headless=headless)
    
    if league_name not in LEAGUE_URLS:
        print(f"[ERROR] League '{league_name}' not found in LEAGUE_URLS")
        print(f"\n[INFO] Available leagues ({len(LEAGUE_URLS)}):")
        for idx, name in enumerate(LEAGUE_URLS.keys(), 1):
            print(f"  {idx}. {name}")
        
        # Try fuzzy match
        print(f"\n[HINT] Try using --all to get all leagues at once:")
        print(f"  python fetch_moj_soccer.py --all")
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
        prime_cookies(driver, SOCCER_BASE_URL, COOKIE_CACHE_KEY)
        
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
            persist_cookies(driver, COOKIE_CACHE_KEY)
            driver.quit()


def load_all_soccer_leagues(headless: bool = True) -> pd.DataFrame:
    """
    Load odds from ALL available soccer leagues and save to ONE CSV file
    Uses ONE browser instance for all leagues (much faster)
    
    Args:
        headless: Run browser in background (MoJ-compatible headless by default)
    
    Returns:
        DataFrame with odds from all leagues combined
    """
    global LEAGUE_URLS
    
    # Discover leagues if not already done
    if not LEAGUE_URLS:
        print("[INFO] Discovering available leagues...")
        LEAGUE_URLS = discover_soccer_leagues(headless=headless)
    
    if not LEAGUE_URLS:
        print("[ERROR] No leagues found")
        return pd.DataFrame()
    
    print(f"\n{'='*60}")
    print(f"FETCHING ALL LEAGUES ({len(LEAGUE_URLS)} total)")
    print(f"{'='*60}")
    
    all_matches = []
    leagues_with_data = 0
    driver = None
    fresh_leagues = {}
    removed_leagues = []
    original_order = list(LEAGUE_URLS.items())
    
    result_df = pd.DataFrame()
    try:
        # Create ONE browser instance for all leagues
        print("[INFO] Starting browser (reusing for all leagues)...")
        driver = create_driver(headless=headless)
        prime_cookies(driver, SOCCER_BASE_URL, COOKIE_CACHE_KEY)
        
        for idx, (league_name, league_url) in enumerate(original_order, 1):
            print(f"\n[{idx}/{len(original_order)}] Processing: {league_name}")
            
            try:
                # Scrape using the shared driver
                matches = scrape_moj_odds(driver, league_url, league_name)
                
                if matches:
                    # Convert to DataFrame
                    df = normalize_to_dataframe(matches)
                    
                    if not df.empty:
                        all_matches.append(df)
                        leagues_with_data += 1
                        fresh_leagues[league_name] = league_url
                        print(f"[SUCCESS] Got {len(df)} matches from {league_name}")
                    else:
                        print(f"[SKIP] No data from {league_name}")
                        removed_leagues.append(league_name)
                else:
                    print(f"[SKIP] No matches from {league_name}")
                    removed_leagues.append(league_name)
                    
            except Exception as e:
                print(f"[ERROR] Failed to fetch {league_name}: {e}")
                # Keep the league in cache so we can retry next run
                fresh_leagues.setdefault(league_name, league_url)
                continue
        
        if all_matches:
            combined_df = pd.concat(all_matches, ignore_index=True)
            print(f"\n{'='*60}")
            print(f"[SUCCESS] Combined {len(combined_df)} matches from {leagues_with_data} leagues")
            print(f"{'='*60}")
            
            # Save ONE CSV file with all leagues (overwrites previous file)
            csv_filename = "moj_all_leagues.csv"
            csv_path = SOCCER_DATA_DIR / csv_filename
            combined_df.to_csv(csv_path, index=False, encoding='utf-8')
            print(f"\n[SAVED] {csv_filename}")
            print(f"[LOCATION] {csv_path}")
            print(f"[TOTAL] {len(combined_df)} matches from {leagues_with_data} leagues")
            
            # Add timestamp to output for reference
            timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            print(f"[SCRAPED AT] {timestamp}")
            
            result_df = combined_df
        else:
            print("\n[ERROR] No data from any league")
            result_df = pd.DataFrame()
            
    finally:
        if driver:
            print("\n[INFO] Closing browser...")
            persist_cookies(driver, COOKIE_CACHE_KEY)
            driver.quit()

    # Update cached leagues to only include ones that returned data
    if fresh_leagues:
        LEAGUE_URLS = dict(fresh_leagues)
    else:
        LEAGUE_URLS = {}

    if removed_leagues:
        removed_str = ", ".join(sorted(set(removed_leagues)))
        print(f"\n[INFO] Removing leagues with no matches: {removed_str}")

    save_cache(LEAGUE_CACHE_NAME, LEAGUE_URLS)
    return result_df


if __name__ == "__main__":
    import sys
    
    if len(sys.argv) > 1 and sys.argv[1] == "--discover":
        # Discover available leagues
        leagues = discover_soccer_leagues(headless=True)
        print("\n" + "="*60)
        print("DISCOVERED LEAGUES")
        print("="*60)
        for name, url in leagues.items():
            print(f"{name}: {url}")
        
        print("\n[INFO] Leagues will be auto-used when running scraper")
    
    elif len(sys.argv) > 1 and sys.argv[1] == "--all":
        # Scrape all available leagues
        df = load_all_soccer_leagues(headless=True)
        
        if not df.empty:
            print(f"\n[TOTAL] Fetched {len(df)} matches from all leagues")
            print("\nFirst 10 rows:")
            print(df.head(10).to_string())
        else:
            print("\n[ERROR] No data fetched from any league")
    
    else:
        # Default: Auto-discover and scrape all leagues
        print("MoJ Soccer Scraper")
        print("="*60)
        print("\nUsage:")
        print("  python fetch_moj_soccer.py              # Auto-scrape all leagues (default)")
        print("  python fetch_moj_soccer.py --discover   # Only discover leagues (no scraping)")
        print("  python fetch_moj_soccer.py --all        # Same as default")
        print()
        
        # Automatically scrape all leagues
        df = load_all_soccer_leagues(headless=True)
        
        if not df.empty:
            print(f"\n[TOTAL] Fetched {len(df)} matches from all leagues")
            print("\nFirst 10 rows:")
            print(df.head(10).to_string())
        else:
            print("\n[ERROR] No data fetched from any league")
