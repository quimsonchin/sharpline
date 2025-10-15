"""
Fetch MoJ Tennis odds using Selenium
This fetcher is specific to tennis HTML structure on MoJ website.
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


# Base URL for tennis betting
TENNIS_BASE_URL = "https://miseojeu.lotoquebec.com/en/betting-offer/tennis"
TENNIS_BASE_DOMAIN = "https://miseojeu.lotoquebec.com"

# Directory for saving tennis data
TENNIS_DATA_DIR = Path(__file__).parent.parent.parent / "sports_data" / "tennis"
TENNIS_DATA_DIR.mkdir(parents=True, exist_ok=True)

TOURNAMENT_CACHE_NAME = "tennis_tournaments"
COOKIE_CACHE_KEY = "tennis"
TOURNAMENT_URLS = load_cache(TOURNAMENT_CACHE_NAME, max_age_hours=12) or {}

COLLECT_MATCHES_JS_2WAY = """
const results = [];
const homeCells = document.querySelectorAll('td.gabarit3colonne1.selectable');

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
    const awayCell = row.querySelector('td.gabarit3colonne2.selectable');
    if (!awayCell) {
        return;
    }

    const homeInfo = readCell(homeCell);
    const awayInfo = readCell(awayCell);

    const timeCell = row.querySelector('td.colonneHeureAvecIcones');
    const record = {
        home: homeInfo.name || '',
        away: awayInfo.name || '',
        homeOdds: homeInfo.odds || '',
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


def discover_tennis_tournaments(headless: bool = True, force_refresh: bool = False) -> dict:
    """
    Scan MoJ website to discover all available tennis tournaments
    
    Args:
        headless: Run browser in background (MoJ-compatible headless by default)
    
    Returns:
        Dictionary mapping tournament names to URLs
    """
    global TOURNAMENT_URLS

    if not force_refresh and TOURNAMENT_URLS:
        return TOURNAMENT_URLS.copy()

    driver = None
    try:
        print(f"\n{'='*60}")
        print("DISCOVERING TENNIS TOURNAMENTS")
        print(f"{'='*60}")
        
        driver = create_driver(headless=headless)
        prime_cookies(driver, TENNIS_BASE_URL, COOKIE_CACHE_KEY)
        
        print(f"\n[INFO] Loading: {TENNIS_BASE_URL}")
        driver.get(TENNIS_BASE_URL)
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
        
        # Click the Tennis menu to expand it (Activity ID 36)
        try:
            print("[INFO] Clicking Tennis menu to expand tournaments...")
            
            clicked = False
            
            # Method 1: By onclick attribute
            try:
                tennis_link = driver.find_element(By.CSS_SELECTOR, "a[onclick*='ouvrirActivite(36)']")
                tennis_link.click()
                clicked = True
            except:
                pass
            
            # Method 2: By span text containing "Tennis"
            if not clicked:
                try:
                    spans = driver.find_elements(By.TAG_NAME, "span")
                    for span in spans:
                        if span.get_attribute("id") and "nomActivite-36" in span.get_attribute("id"):
                            parent_link = span.find_element(By.XPATH, "..")
                            parent_link.click()
                            clicked = True
                            break
                except:
                    pass
            
            if clicked:
                # Wait for menu to expand by checking for tournament elements
                try:
                    WebDriverWait(driver, 5).until(
                        EC.presence_of_element_located((By.CSS_SELECTOR, "li[idactivite]"))
                    )
                    print("[INFO] Tennis menu expanded")
                except TimeoutException:
                    print("[WARNING] Menu may not have expanded properly")
            else:
                print("[WARNING] Could not find Tennis menu to click")
                
        except Exception as e:
            print(f"[WARNING] Error clicking Tennis menu: {e}")
        
        discovered_tournaments = {}
        
        # Try to find tournament links from the menu structure
        try:
            print("\n[INFO] Searching for tournament elements...")
            
            try:
                WebDriverWait(driver, 10).until(
                    EC.presence_of_element_located((By.CSS_SELECTOR, "li[idactivite]"))
                )
            except TimeoutException:
                print("[ERROR] Timeout waiting for tournament elements")
                return {}
            
            parent_items = driver.find_elements(By.CSS_SELECTOR, "li[idactivite]")
            
            print(f"[INFO] Found {len(parent_items)} potential tournaments")
            
            for idx, parent in enumerate(parent_items, 1):
                if idx % 10 == 0:
                    print(f"[PROGRESS] Processing item {idx}/{len(parent_items)}... ({len(discovered_tournaments)} found)")
                
                try:
                    # Get the first link which should have the tournament name
                    link = parent.find_element(By.TAG_NAME, "a")
                    raw_href = link.get_attribute("href") or ""
                    href = ensure_absolute_url(TENNIS_BASE_DOMAIN, raw_href)
                    if not href:
                        continue

                    link_text = (link.text or "").strip()
                    match_count = parse_match_count(link_text)
                    if match_count is not None and match_count <= 0:
                        continue
                    
                    # Get the name from span
                    span = link.find_element(By.TAG_NAME, "span")
                    name = span.text.strip()
                    
                    # Remove bet count from name (e.g., "(155)")
                    name = name.split("(")[0].strip()
                    
                    # Case 1: This is a "Matches" link - get parent tournament name
                    if name == "Matches" and href and "matches" in href.lower():
                        # Try to find parent tournament name
                        try:
                            # Navigate up: li -> ul -> li (parent tournament)
                            parent_ul = parent.find_element(By.XPATH, "..")
                            parent_tournament_li = parent_ul.find_element(By.XPATH, "..")
                            
                            # Get the tournament name from parent
                            parent_link = parent_tournament_li.find_element(By.TAG_NAME, "a")
                            parent_span = parent_link.find_element(By.TAG_NAME, "span")
                            tournament_name = parent_span.text.strip().split("(")[0].strip()
                            
                            if tournament_name and tournament_name not in discovered_tournaments:
                                discovered_tournaments[tournament_name] = href
                                print(f"[FOUND] {tournament_name}")
                        except:
                            # Couldn't find parent, skip
                            pass
                    
                    # Case 2: Direct matches link (tournament name is in the same element)
                    elif href and "matches" in href.lower() and name and name != "Matches":
                        if name not in discovered_tournaments:
                            discovered_tournaments[name] = href
                            print(f"[FOUND] {name}")
                        
                except Exception:
                    # Skip items that don't match the expected structure
                    continue
            
            # Fallback method - look for any links with /tennis/ and /matches
            if not discovered_tournaments:
                print("[INFO] Trying fallback method...")
                
                all_links = driver.find_elements(By.CSS_SELECTOR, "a[href*='/tennis/'][href*='/matches']")
                for link in all_links:
                    try:
                        raw_href = link.get_attribute("href") or ""
                        href = ensure_absolute_url(TENNIS_BASE_DOMAIN, raw_href)
                        text = (link.text or "").strip()
                        match_count = parse_match_count(text)
                        if match_count is not None and match_count <= 0:
                            continue
                        
                        if href and text and len(text) > 3:
                            # Clean up name
                            text = text.split("(")[0].strip()
                            
                            if text and text not in discovered_tournaments:
                                discovered_tournaments[text] = href
                                print(f"[FOUND] {text}")
                    except:
                        continue
        
        except Exception as e:
            print(f"[ERROR] Discovery failed: {e}")
        
        if discovered_tournaments:
            print(f"\n[SUCCESS] Discovered {len(discovered_tournaments)} tournaments")
            TOURNAMENT_URLS = dict(discovered_tournaments)
            save_cache(TOURNAMENT_CACHE_NAME, TOURNAMENT_URLS)
        else:
            print("\n[INFO] No tournaments auto-discovered")
            if not TOURNAMENT_URLS:
                TOURNAMENT_URLS = {}
        
        return TOURNAMENT_URLS.copy()
        
    except Exception as e:
        print(f"[ERROR] Failed to discover tournaments: {e}")
        return TOURNAMENT_URLS.copy()
    
    finally:
        if driver:
            persist_cookies(driver, COOKIE_CACHE_KEY)
            driver.quit()


def scrape_moj_odds(driver: webdriver.Chrome, tournament_url: str, tournament_name: str) -> List[Dict]:
    """
    Scrape tennis odds data from MoJ website for a specific tournament.
    Note: Tennis has 2-way markets (no draw) - Player A vs Player B
    
    Args:
        driver: Selenium WebDriver instance
        tournament_url: URL of the tournament page
        tournament_name: Name of the tournament
    
    Returns:
        List of match dictionaries with odds data (player_a, player_b)
    """
    print(f"\n[INFO] Loading: {tournament_url}")
    driver.get(tournament_url)
    
    # Accept cookies if popup appears
    try:
        cookie_button = WebDriverWait(driver, 3).until(
            EC.element_to_be_clickable((By.ID, "didomi-notice-agree-button"))
        )
        cookie_button.click()
        time.sleep(0.5)  # Brief wait for banner to disappear
    except:
        pass  # No cookie popup or already accepted
    
    # Ensure "Match winner - 2 way" section is expanded
    try:
        print("[INFO] Ensuring 'Match winner - 2 way' section is expanded...")
        
        # Try multiple methods to find and expand the Match Winner section
        expanded = False
        
        # Method 1: Look for expand/collapse button with specific name
        expand_buttons = driver.find_elements(By.CSS_SELECTOR, "img[name='Match winner - 2 way']")
        if expand_buttons:
            for btn in expand_buttons:
                try:
                    # Check if it's currently closed (arrow pointing right)
                    if "ferme" in btn.get_attribute("src") or "closed" in btn.get_attribute("src"):
                        btn.click()
                        print("[INFO] Expanded 'Match winner - 2 way' section via button")
                        time.sleep(1)
                        expanded = True
                        break
                    else:
                        print("[INFO] 'Match winner - 2 way' section already expanded")
                        expanded = True
                        break
                except Exception as e:
                    print(f"[WARNING] Could not click expand button: {e}")
        
        # Method 2: Try alternative: click by h3 text
        if not expanded:
            try:
                h3_elements = driver.find_elements(By.TAG_NAME, "h3")
                for h3 in h3_elements:
                    if "Match winner - 2 way" in h3.text or "Match winner" in h3.text:
                        h3.click()
                        print("[INFO] Clicked Match winner section via h3")
                        time.sleep(1)
                        expanded = True
                        break
            except:
                pass
        
        # Method 3: Look for any expandable section and try to expand it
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
        print(f"[WARNING] Error handling 'Match winner - 2 way' section: {e}")
    
    # Optimized scrolling: single scroll to trigger lazy loading
    try:
        # Scroll to bottom to trigger lazy loading
        driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
        # Wait for content to be present (smart wait instead of fixed sleep)
        WebDriverWait(driver, 8).until(
            EC.presence_of_element_located((By.CSS_SELECTOR, "td.gabarit3colonne1.selectable"))
        )
    except TimeoutException:
        print(f"[WARNING] Timeout waiting for match elements after scroll")
    except Exception as e:
        print(f"[WARNING] Scrolling failed: {e}")
    
    # Extract odds data
    matches = []
    
    # Find table rows with match data
    try:
        # Wait for odds elements to be present
        try:
            WebDriverWait(driver, 15).until(
                EC.presence_of_element_located((By.CSS_SELECTOR, "td.gabarit3colonne1.selectable span.souligne"))
            )
            # No additional sleep needed - WebDriverWait already ensures elements are present
        except TimeoutException:
            print("[WARNING] Timeout waiting for match elements")
            return matches
        
        raw_rows = []
        try:
            raw_rows = driver.execute_script(COLLECT_MATCHES_JS_2WAY)
        except Exception as exc:
            print(f"[DEBUG] JS extraction failed: {exc}")

        if raw_rows:
            for record in raw_rows:
                match_data = {"league": tournament_name}

                player_a = (record.get("home") or "").strip()
                player_b = (record.get("away") or "").strip()
                if player_a:
                    match_data["home"] = player_a
                if player_b:
                    match_data["away"] = player_b

                home_odds = parse_odds(record.get("homeOdds"))
                away_odds = parse_odds(record.get("awayOdds"))
                if home_odds is not None:
                    match_data["home_odds"] = home_odds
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
                    match_data["draw_odds"] = None
                    matches.append(match_data)

            if matches:
                print(f"[SUCCESS] Extracted {len(matches)} matches from {tournament_name}")
                return matches

        # Look for cells within the "Match winner - 2 way" expandable section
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
            player_a_cells = match_winner_section.find_elements(By.CSS_SELECTOR, "td.gabarit3colonne1.selectable")
            print(f"[INFO] Found {len(player_a_cells)} potential tennis matches in Match Winner section")
        else:
            print("[WARNING] Could not find Match Winner section, using fallback method")
            player_a_cells = driver.find_elements(By.CSS_SELECTOR, "td.gabarit3colonne1.selectable")
            print(f"[INFO] Found {len(player_a_cells)} potential tennis matches (fallback)")

        if not player_a_cells:
            print("[WARNING] No match data found on page")
            return matches

        # For each Player A cell, find Player B sibling
        for idx, player_a_cell in enumerate(player_a_cells, 1):
            try:
                # Get the parent row
                parent = player_a_cell.find_element(By.XPATH, "..")
                
                # Find Player B (gabarit3colonne2) cell in same row
                player_b_cell = parent.find_element(By.CSS_SELECTOR, "td.gabarit3colonne2.selectable")
                
                # Validate this is a tennis match (should have both players)
                if not (player_a_cell and player_b_cell):
                    print(f"[DEBUG] Skipping row {idx}: Missing player data")
                    continue
                
                # Additional validation: check if cells contain player names and odds
                player_a_text = player_a_cell.text.strip()
                player_b_text = player_b_cell.text.strip()
                
                if not (player_a_text and player_b_text):
                    print(f"[DEBUG] Skipping row {idx}: Empty player cells")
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
                
                # Extract match data (tennis is 2-way: Player A vs Player B)
                match_data = extract_tennis_match(player_a_cell, player_b_cell, tournament_name, idx)
                if match_data:
                    # Add datetime information
                    if match_date and match_time:
                        try:
                            # Combine date and time
                            datetime_str = f"{match_date} {match_time}"
                            match_data["match_datetime_utc"] = pd.to_datetime(datetime_str, errors='coerce')
                        except:
                            pass
                    
                    matches.append(match_data)
                    if len(matches) % 10 == 0:
                        print(f"[PROGRESS] Extracted {len(matches)} matches...")
            except Exception as e:
                # Skip this match if we can't find both players
                continue
        
        print(f"[SUCCESS] Extracted {len(matches)} matches from {tournament_name}")
        return matches
        
    except Exception as e:
        print(f"[ERROR] Failed to find match data: {e}")
        return matches


def extract_tennis_match(player_a_cell, player_b_cell, tournament_name: str, idx: int) -> Optional[Dict]:
    """
    Extract tennis match data from MoJ selectable cells (2-way market)
    
    Tennis HTML structure:
    <td class="gabarit3colonne1 selectable" descactivite="Alexander Zverev">
      <span class="souligne">
        Alexander Zverev<br>
        2.10<br>
      </span>
    </td>
    <td class="gabarit3colonne2 selectable" descactivite="Taylor Fritz">
      <span class="souligne">
        Taylor Fritz<br>
        1.50<br>
      </span>
    </td>
    """
    try:
        match_data = {
            "league": tournament_name,
        }
        
        # Extract Player A name and odds
        try:
            player_a_name = player_a_cell.get_attribute("descactivite")
            if player_a_name:
                match_data["home"] = player_a_name  # Use "home" for Player A
            
            # Get odds from souligne span
            souligne = player_a_cell.find_element(By.CLASS_NAME, "souligne")
            lines = souligne.text.strip().split('\n')
            if len(lines) >= 2:
                if not player_a_name:
                    match_data["home"] = lines[0].strip()
                match_data["home_odds"] = parse_odds(lines[1].strip())
        except:
            pass
        
        # Extract Player B name and odds
        try:
            player_b_name = player_b_cell.get_attribute("descactivite")
            if player_b_name:
                match_data["away"] = player_b_name  # Use "away" for Player B
            
            souligne = player_b_cell.find_element(By.CLASS_NAME, "souligne")
            lines = souligne.text.strip().split('\n')
            if len(lines) >= 2:
                if not player_b_name:
                    match_data["away"] = lines[0].strip()
                match_data["away_odds"] = parse_odds(lines[1].strip())
        except:
            pass
        
        # Tennis has NO draw odds - set to None
        match_data["draw_odds"] = None
        
        # Return if we have both players and odds
        if "home_odds" in match_data and "away_odds" in match_data:
            return match_data
        
        return None
        
    except Exception as e:
        return None


def parse_odds(text: str) -> Optional[float]:
    """Parse odds text to float"""
    try:
        return float(text)
    except:
        return None


def normalize_to_dataframe(matches: List[Dict]) -> pd.DataFrame:
    """
    Convert raw match data to standardized DataFrame
    Tennis-specific: draw_odds will be None
    
    Args:
        matches: List of match dictionaries
    
    Returns:
        DataFrame with standardized columns
    """
    if not matches:
        return pd.DataFrame()
    
    df = pd.DataFrame(matches)
    
    # Required columns for pipeline (tennis has no draw)
    required_cols = ["league", "match_datetime_utc", "home", "away", "home_odds", "draw_odds", "away_odds"]
    
    # Add missing columns
    for col in required_cols:
        if col not in df.columns:
            if col == "match_datetime_utc":
                df[col] = pd.NaT
            elif col == "draw_odds":
                df[col] = None  # Tennis has no draw
            elif col in ["home_odds", "away_odds"]:
                df[col] = None
            else:
                df[col] = ""
    
    # Select and reorder columns
    df = df[required_cols]
    
    # Drop rows with no odds data
    df = df.dropna(subset=["home_odds"], how="all")
    
    return df


def load_tennis_tournament(tournament_name: str, tz_local: str = "America/Toronto", headless: bool = True) -> pd.DataFrame:
    """
    Main function to load odds for a tennis tournament using Selenium
    Public API used by compare_driver_tennis.py
    
    Args:
        tournament_name: Name of the tournament
        tz_local: Timezone (unused, kept for compatibility with compare_driver)
        headless: Run browser in background (MoJ-compatible headless by default)
    
    Returns:
        DataFrame with odds data
    """
    global TOURNAMENT_URLS
    
    # Auto-discover tournaments if TOURNAMENT_URLS is empty
    if not TOURNAMENT_URLS:
        print("[INFO] No tournaments configured, auto-discovering...")
        TOURNAMENT_URLS = discover_tennis_tournaments(headless=headless)
    
    if tournament_name not in TOURNAMENT_URLS:
        print(f"[ERROR] Tournament '{tournament_name}' not found in TOURNAMENT_URLS")
        print(f"\n[INFO] Available tournaments ({len(TOURNAMENT_URLS)}):")
        for idx, name in enumerate(TOURNAMENT_URLS.keys(), 1):
            print(f"  {idx}. {name}")
        
        print(f"\n[HINT] Try using --all to get all tournaments at once:")
        print(f"  python fetch_moj_tennis.py --all")
        return pd.DataFrame()
    
    driver = None
    try:
        print(f"\n{'='*60}")
        print(f"FETCHING MoJ TENNIS ODDS")
        print(f"Tournament: {tournament_name}")
        print(f"{'='*60}")
        
        # Create driver
        print("[INFO] Starting Chrome browser...")
        driver = create_driver(headless=headless)
        prime_cookies(driver, TENNIS_BASE_URL, COOKIE_CACHE_KEY)
        
        # Scrape odds
        tournament_url = TOURNAMENT_URLS[tournament_name]
        matches = scrape_moj_odds(driver, tournament_url, tournament_name)
        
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


def load_all_tennis_tournaments(headless: bool = True) -> pd.DataFrame:
    """
    Load odds from ALL available tennis tournaments and save to ONE CSV file
    Uses ONE browser instance for all tournaments (much faster)
    
    Args:
        headless: Run browser in background
    
    Returns:
        DataFrame with odds from all tournaments combined
    """
    global TOURNAMENT_URLS
    
    # Discover tournaments if not already done
    if not TOURNAMENT_URLS:
        print("[INFO] Discovering available tournaments...")
        TOURNAMENT_URLS = discover_tennis_tournaments(headless=headless)
    
    if not TOURNAMENT_URLS:
        print("[ERROR] No tournaments found")
        return pd.DataFrame()
    
    print(f"\n{'='*60}")
    print(f"FETCHING ALL TENNIS TOURNAMENTS ({len(TOURNAMENT_URLS)} total)")
    print(f"{'='*60}")
    
    all_matches = []
    tournaments_with_data = 0
    driver = None
    fresh_tournaments = {}
    removed_tournaments = []
    original_order = list(TOURNAMENT_URLS.items())
    result_df = pd.DataFrame()

    try:
        # Create ONE browser instance for all tournaments
        print("[INFO] Starting browser (reusing for all tournaments)...")
        driver = create_driver(headless=headless)
        prime_cookies(driver, TENNIS_BASE_URL, COOKIE_CACHE_KEY)
        
        for idx, (tournament_name, tournament_url) in enumerate(original_order, 1):
            print(f"\n[{idx}/{len(original_order)}] Processing: {tournament_name}")
            
            try:
                # Scrape using the shared driver
                matches = scrape_moj_odds(driver, tournament_url, tournament_name)
                
                if matches:
                    # Convert to DataFrame
                    df = normalize_to_dataframe(matches)
                    
                    if not df.empty:
                        all_matches.append(df)
                        tournaments_with_data += 1
                        fresh_tournaments[tournament_name] = tournament_url
                        print(f"[SUCCESS] Got {len(df)} matches from {tournament_name}")
                    else:
                        print(f"[SKIP] No data from {tournament_name}")
                        removed_tournaments.append(tournament_name)
                else:
                    print(f"[SKIP] No matches from {tournament_name}")
                    removed_tournaments.append(tournament_name)
                    
            except Exception as e:
                print(f"[ERROR] Failed to fetch {tournament_name}: {e}")
                fresh_tournaments.setdefault(tournament_name, tournament_url)
                continue
        
        if all_matches:
            combined_df = pd.concat(all_matches, ignore_index=True)
            print(f"\n{'='*60}")
            print(f"[SUCCESS] Combined {len(combined_df)} matches from {tournaments_with_data} tournaments")
            print(f"{'='*60}")
            
            # Save ONE CSV file with all tournaments (overwrites previous file)
            csv_filename = "moj_all_tennis.csv"
            csv_path = TENNIS_DATA_DIR / csv_filename
            combined_df.to_csv(csv_path, index=False, encoding='utf-8')
            print(f"\n[SAVED] {csv_filename}")
            print(f"[LOCATION] {csv_path}")
            print(f"[TOTAL] {len(combined_df)} matches from {tournaments_with_data} tournaments")
            
            # Add timestamp to output for reference
            timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            print(f"[SCRAPED AT] {timestamp}")
            
            result_df = combined_df
        else:
            print("\n[ERROR] No data from any tournament")
            result_df = pd.DataFrame()
            
    finally:
        if driver:
            print("\n[INFO] Closing browser...")
            persist_cookies(driver, COOKIE_CACHE_KEY)
            driver.quit()

    if fresh_tournaments:
        TOURNAMENT_URLS = dict(fresh_tournaments)
    else:
        TOURNAMENT_URLS = {}

    if removed_tournaments:
        removed_str = ", ".join(sorted(set(removed_tournaments)))
        print(f"\n[INFO] Removing tournaments with no matches: {removed_str}")

    save_cache(TOURNAMENT_CACHE_NAME, TOURNAMENT_URLS)
    return result_df


if __name__ == "__main__":
    import sys
    
    if len(sys.argv) > 1 and sys.argv[1] == "--discover":
        # Discover available tournaments
        tournaments = discover_tennis_tournaments(headless=True)
        print("\n" + "="*60)
        print("DISCOVERED TENNIS TOURNAMENTS")
        print("="*60)
        for name, url in tournaments.items():
            print(f"{name}: {url}")
        
        print("\n[INFO] Tournaments will be auto-used when running scraper")
    
    elif len(sys.argv) > 1 and sys.argv[1] == "--all":
        # Scrape all available tournaments
        df = load_all_tennis_tournaments(headless=True)
        
        if not df.empty:
            print(f"\n[TOTAL] Fetched {len(df)} matches from all tournaments")
            print("\nFirst 10 rows:")
            print(df.head(10).to_string())
        else:
            print("\n[ERROR] No data fetched from any tournament")
    
    else:
        # Default: Auto-discover and scrape all tournaments
        print("MoJ Tennis Scraper")
        print("="*60)
        print("\nUsage:")
        print("  python fetch_moj_tennis.py              # Auto-scrape all tournaments (default)")
        print("  python fetch_moj_tennis.py --discover   # Only discover tournaments (no scraping)")
        print("  python fetch_moj_tennis.py --all        # Same as default")
        print()
        
        # Automatically scrape all tournaments
        df = load_all_tennis_tournaments(headless=True)
        
        if not df.empty:
            print(f"\n[TOTAL] Fetched {len(df)} matches from all tournaments")
            print("\nFirst 10 rows:")
            print(df.head(10).to_string())
        else:
            print("\n[ERROR] No data fetched from any tournament")

