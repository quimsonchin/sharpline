"""
Fetch MoJ Football odds using Selenium (headless browser automation)
Football activity ID: 15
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


# Base URL for football betting
FOOTBALL_BASE_URL = "https://miseojeu.lotoquebec.com/en/betting-offer/football"
FOOTBALL_BASE_DOMAIN = "https://miseojeu.lotoquebec.com"

# League URL mappings (cached to avoid repeated discovery)
LEAGUE_CACHE_NAME = "football_leagues"
COOKIE_CACHE_KEY = "football"
LEAGUE_URLS = load_cache(LEAGUE_CACHE_NAME, max_age_hours=12) or {}

# Directory for saving football data
FOOTBALL_DATA_DIR = Path(__file__).parent.parent.parent / "sports_data" / "football"
FOOTBALL_DATA_DIR.mkdir(parents=True, exist_ok=True)

COLLECT_MATCHES_JS = """
const results = [];

const DISALLOWED = ['double chance', 'goal spread', 'first half', 'first quarter', 'total goals', 'total points', 'with goal spread', 'draw no bet', 'handicap', 'alternate'];
const ALT_MARKET_KEYWORDS = [' or ', ' ou ', ' double chance', ' draw no bet', ' tie no bet', ' to qualify', ' qualification', ' spread', ' handicap', ' total ', ' total-', ' total_', ' total.', ' total,', ' alternate'];

const isStandardMarket = (homeName, drawName, awayName) => {
    const haystack = [homeName || '', drawName || '', awayName || '']
        .join(' ')
        .toLowerCase();
    if (!haystack.trim()) {
        return false;
    }
    return !ALT_MARKET_KEYWORDS.some((token) => haystack.includes(token));
};

const findMatchWinnerContainers = () => {
    const containers = [];
    const expandBlocks = document.querySelectorAll('div.expand');
    expandBlocks.forEach((block) => {
        const titleEl = block.querySelector('h3');
        if (!titleEl) {
            return;
        }
        const title = titleEl.textContent ? titleEl.textContent.toLowerCase() : '';
        if (!title.includes('match winner')) {
            return;
        }
        // Accept both 2-way and 3-way markets
        if (!title.includes('2 way') && !title.includes('3 way')) {
            return;
        }
        if (DISALLOWED.some((term) => title.includes(term))) {
            return;
        }

        let sibling = block.nextElementSibling;
        while (sibling) {
            if (sibling.hasAttribute('expandableid') || sibling.hasAttribute('expandid')) {
                containers.push(sibling);
                break;
            }
            sibling = sibling.nextElementSibling;
        }
    });
    return containers;
};

let sections = findMatchWinnerContainers();

// Fallback: if no "Match winner - 3 way" sections found, look for simple tables
// This handles 2-way markets like NFL
if (sections.length === 0) {
    const tables = document.querySelectorAll('table');
    sections = Array.from(tables);
}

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

sections.forEach((section) => {
    const rows = section.querySelectorAll('tr');
    rows.forEach((row) => {
        const selectableCells = Array.from(row.querySelectorAll('td.selectable'));
        if (selectableCells.length < 2) {
            return;
        }

        const homeCell = selectableCells[0];
        const drawCell = selectableCells.length >= 3 ? selectableCells[1] : null;
        const awayCell = selectableCells[selectableCells.length - 1];

        const homeInfo = readCell(homeCell);
        const drawInfo = drawCell ? readCell(drawCell) : { name: '', odds: '' };
        const awayInfo = readCell(awayCell);

        if (!homeInfo.name && !awayInfo.name) {
            return;
        }
        if (!isStandardMarket(homeInfo.name, drawInfo.name, awayInfo.name)) {
            return;
        }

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
});

return results;
"""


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


ALT_MARKET_KEYWORDS = (
    " or ",
    " ou ",
    " double chance",
    " draw no bet",
    " draw-no-bet",
    " tie no bet",
    " handicap",
    " spread",
    " to qualify",
    " qualification",
    " alternate",
    " total ",
    " total-",
    " total_",
    " total.",
    " total,",
    " total points",
    " total goals",
)


def is_standard_moneyline_market(home: str, draw_label: str, away: str) -> bool:
    """
    Return True when the trio of labels points to a regular 1X2 market.
    Filters out alt lines such as double chance, spreads, or totals that
    occasionally appear inside the match winner sections.
    """
    haystack = " ".join(
        filter(
            None,
            [
                (home or "").strip(),
                (draw_label or "").strip(),
                (away or "").strip(),
            ],
        )
    ).lower()
    if not haystack:
        return False
    return not any(token in haystack for token in ALT_MARKET_KEYWORDS)


def discover_football_leagues(headless: bool = True, force_refresh: bool = False) -> dict:
    """
    Scan MoJ website to discover all available football leagues
    
    Args:
        headless: Run browser in background
        force_refresh: Force refresh of cached leagues
    
    Returns:
        Dictionary mapping league names to URLs
    """
    global LEAGUE_URLS

    if not force_refresh and LEAGUE_URLS:
        return LEAGUE_URLS.copy()

    driver = None
    try:
        print(f"\n{'='*60}")
        print("DISCOVERING FOOTBALL LEAGUES")
        print(f"{'='*60}")
        
        driver = create_driver(headless=headless)
        prime_cookies(driver, FOOTBALL_BASE_URL, COOKIE_CACHE_KEY)
        
        print(f"\n[INFO] Loading: {FOOTBALL_BASE_URL}")
        driver.get(FOOTBALL_BASE_URL)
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
        
        # Click the Football menu to expand it (Activity ID 15)
        try:
            print("[INFO] Clicking Football menu to expand leagues...")
            
            # Try multiple methods to find and click the Football menu
            clicked = False
            
            # Method 1: By onclick attribute
            try:
                football_link = driver.find_element(By.CSS_SELECTOR, "a[onclick*='ouvrirActivite(15)']")
                football_link.click()
                clicked = True
            except:
                pass
            
            # Method 2: By span text containing "Football"
            if not clicked:
                try:
                    spans = driver.find_elements(By.TAG_NAME, "span")
                    for span in spans:
                        if span.get_attribute("id") and "nomActivite-15" in span.get_attribute("id"):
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
                    print("[INFO] Football menu expanded")
                except TimeoutException:
                    print("[WARNING] Menu may not have expanded properly")
            else:
                print("[WARNING] Could not find Football menu to click")
                
        except Exception as e:
            print(f"[WARNING] Error clicking Football menu: {e}")
        
        discovered_leagues = {}
        
        # Try to find league links from the menu structure
        try:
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
                    href = ensure_absolute_url(FOOTBALL_BASE_DOMAIN, raw_href)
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
            
            # Method 2: Fallback - look for any links with /football/ and /matches
            if not discovered_leagues:
                print("[INFO] Trying fallback method...")
                
                all_links = driver.find_elements(By.CSS_SELECTOR, "a[href*='/football/'][href*='/matches']")
                for link in all_links:
                    try:
                        raw_href = link.get_attribute("href") or ""
                        href = ensure_absolute_url(FOOTBALL_BASE_DOMAIN, raw_href)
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
    
    # Ensure "Match winner" section is expanded (handles both 2-way and 3-way)
    try:
        print("[INFO] Ensuring 'Match winner' section is expanded...")
        
        # Try multiple methods to find and expand the Match Winner section
        expanded = False
        
        # Method 1: Look for expand/collapse button with specific names
        for button_name in ['Match winner - 2 way', 'Match winner - 3 way', 'Match winner']:
            expand_buttons = driver.find_elements(By.CSS_SELECTOR, f"img[name='{button_name}']")
            if expand_buttons:
                for btn in expand_buttons:
                    try:
                        # Check if it's currently closed (arrow pointing right)
                        src = btn.get_attribute("src") or ""
                        if "ferme" in src or "closed" in src:
                            btn.click()
                            print(f"[INFO] Expanded '{button_name}' section via button")
                            time.sleep(1)
                            expanded = True
                            break
                        else:
                            print(f"[INFO] '{button_name}' section already expanded")
                            expanded = True
                            break
                    except Exception as e:
                        print(f"[WARNING] Could not click expand button: {e}")
                if expanded:
                    break
        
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
                            src = expand_btn.get_attribute("src") or ""
                            if "ferme" in src or "closed" in src:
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
        print(f"[WARNING] Error handling Match winner section: {e}")
    
    # Optimized scrolling: single scroll to trigger lazy loading
    try:
        # Scroll to bottom to trigger lazy loading
        driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
        time.sleep(2)  # Give page time to load after scroll
        
        # Wait for content to be present (try both 3-way and 2-way market selectors)
        try:
            WebDriverWait(driver, 8).until(
                EC.presence_of_element_located((By.CSS_SELECTOR, "td.gabarit4colonne1.selectable"))
            )
        except TimeoutException:
            # Try 2-way market selector (e.g., NFL)
            WebDriverWait(driver, 8).until(
                EC.presence_of_element_located((By.CSS_SELECTOR, "td.gabarit1colonne1.selectable"))
            )
    except TimeoutException:
        print(f"[WARNING] Timeout waiting for match elements after scroll")
    except Exception as e:
        print(f"[WARNING] Scrolling failed: {e}")
    
    # Extract odds data
    matches = []
    
    # Find table rows with match data
    try:
        # Wait for odds elements to be present AND have text content
        try:
            WebDriverWait(driver, 15).until(
                EC.presence_of_element_located((By.CSS_SELECTOR, "td.gabarit4colonne1.selectable span.souligne"))
            )
        except TimeoutException:
            # Try 2-way market selector (e.g., NFL)
            try:
                WebDriverWait(driver, 15).until(
                    EC.presence_of_element_located((By.CSS_SELECTOR, "td.gabarit1colonne1.selectable span.souligne"))
                )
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
                    continue

                match_data = {"league": league_name}

                home_name = (record.get("home") or "").strip()
                away_name = (record.get("away") or "").strip()
                if not is_standard_moneyline_market(home_name, draw_label, away_name):
                    continue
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

        # Fallback: look for cells manually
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
                home_cells = match_winner_section.find_elements(By.CSS_SELECTOR, "td.selectable[class*='colonne1']")
                print(f"[INFO] Found {len(home_cells)} Match Winner bets in 'Match winner - 3 way' section")
            else:
                print("[WARNING] Could not find Match Winner section, trying fallback method")
                raise Exception("No Match Winner section found")
        except:
            # Fallback: look for all selectable first-column cells (both 3-way and 2-way markets)
            # Try gabarit4colonne1 first (3-way soccer), then gabarit1colonne1 (2-way NFL)
            home_cells = driver.find_elements(By.CSS_SELECTOR, "td.gabarit4colonne1.selectable")
            if not home_cells:
                home_cells = driver.find_elements(By.CSS_SELECTOR, "td.gabarit1colonne1.selectable")
            if not home_cells:
                # Last resort: any selectable cell with colonne1 in the class
                home_cells = driver.find_elements(By.CSS_SELECTOR, "td.selectable[class*='colonne1']")
            print(f"[INFO] Found {len(home_cells)} potential Match Winner bets (fallback method)")
        
        if not home_cells:
            print("[WARNING] No match data found on page")
            return matches
        
        # For each home cell, find its draw and away siblings
        for idx, home_cell in enumerate(home_cells, 1):
            try:
                # Get the parent row
                parent = home_cell.find_element(By.XPATH, "..")
                
                # Collect all selectable cells in the same row
                selectable_cells = parent.find_elements(By.CSS_SELECTOR, "td.selectable")
                if len(selectable_cells) < 2:
                    continue

                draw_cell = selectable_cells[1] if len(selectable_cells) >= 3 else None
                away_cell = selectable_cells[-1]
                
                if away_cell is None:
                    continue
                
                # Additional validation: check if cells contain team names and odds
                home_text = home_cell.text.strip()
                draw_text = draw_cell.text.strip() if draw_cell else ""
                away_text = away_cell.text.strip()
                
                if not (home_text and away_text):
                    continue

                primary_home = home_text.split('\n')[0].strip()
                primary_draw = draw_text.split('\n')[0].strip() if draw_text else ""
                primary_away = away_text.split('\n')[0].strip()
                if not is_standard_moneyline_market(primary_home, primary_draw, primary_away):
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
    Extract match data from MoJ selectable cells. Supports both three-way and two-way markets.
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
        
        # Extract draw odds (skip alternate markets like double chance)
        draw_label = ""
        draw_lines: List[str] = []
        if draw_cell:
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
        
        if not is_standard_moneyline_market(
            match_data.get("home", ""),
            draw_label,
            match_data.get("away", ""),
        ):
            return None
        
        # Return if we have at least odds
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
    """
    if df.empty:
        return df

    original_size = len(df)
    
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

    removed = original_size - len(df)
    if removed > 0:
        print(f"[INFO] Deduplicated {removed} alternate market rows (kept {len(df)} standard bets)")
    
    return df


def load_football_league(league_name: str, tz_local: str = "America/Toronto", headless: bool = True) -> pd.DataFrame:
    """
    Main function to load odds for a football league using Selenium
    Public API used by compare_driver_football.py
    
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
        LEAGUE_URLS = discover_football_leagues(headless=headless)
    
    if league_name not in LEAGUE_URLS:
        print(f"[ERROR] League '{league_name}' not found in LEAGUE_URLS")
        print(f"\n[INFO] Available leagues ({len(LEAGUE_URLS)}):")
        for idx, name in enumerate(LEAGUE_URLS.keys(), 1):
            print(f"  {idx}. {name}")
        
        print(f"\n[HINT] Try using --all to get all leagues at once:")
        print(f"  python fetch_moj_football.py --all")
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
        prime_cookies(driver, FOOTBALL_BASE_URL, COOKIE_CACHE_KEY)
        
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


def load_all_football_leagues(headless: bool = True) -> pd.DataFrame:
    """
    Load odds from ALL available football leagues and save to ONE CSV file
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
        LEAGUE_URLS = discover_football_leagues(headless=headless)
    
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
        prime_cookies(driver, FOOTBALL_BASE_URL, COOKIE_CACHE_KEY)
        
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
                fresh_leagues.setdefault(league_name, league_url)
                continue
        
        if all_matches:
            combined_df = pd.concat(all_matches, ignore_index=True)
            print(f"\n{'='*60}")
            print(f"[SUCCESS] Combined {len(combined_df)} matches from {leagues_with_data} leagues")
            print(f"{'='*60}")
            
            # Save ONE CSV file with all leagues (overwrites previous file)
            csv_filename = "moj_all_leagues.csv"
            csv_path = FOOTBALL_DATA_DIR / csv_filename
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
        leagues = discover_football_leagues(headless=True)
        print("\n" + "="*60)
        print("DISCOVERED LEAGUES")
        print("="*60)
        for name, url in leagues.items():
            print(f"{name}: {url}")
        
        print("\n[INFO] Leagues will be auto-used when running scraper")
    
    elif len(sys.argv) > 1 and sys.argv[1] == "--all":
        # Scrape all available leagues
        df = load_all_football_leagues(headless=True)
        
        if not df.empty:
            print(f"\n[TOTAL] Fetched {len(df)} matches from all leagues")
            print("\nFirst 10 rows:")
            print(df.head(10).to_string())
        else:
            print("\n[ERROR] No data fetched from any league")
    
    else:
        # Default: Auto-discover and scrape all leagues
        print("MoJ Football Scraper")
        print("="*60)
        print("\nUsage:")
        print("  python fetch_moj_football.py              # Auto-scrape all leagues (default)")
        print("  python fetch_moj_football.py --discover   # Only discover leagues (no scraping)")
        print("  python fetch_moj_football.py --all        # Same as default")
        print()
        
        # Automatically scrape all leagues
        df = load_all_football_leagues(headless=True)
        
        if not df.empty:
            print(f"\n[TOTAL] Fetched {len(df)} matches from all leagues")
            print("\nFirst 10 rows:")
            print(df.head(10).to_string())
        else:
            print("\n[ERROR] No data fetched from any league")

