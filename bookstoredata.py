from playwright.sync_api import sync_playwright
import re
import csv
import time

# Regex to find emails in text
EMAIL_REGEX = r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-z]{2,}"

def extract_email_from_text(text):
    """Find the first email address in the given text."""
    emails = re.findall(EMAIL_REGEX, text)
    return emails[0] if emails else None

def scrape_yellowpages():
    all_data = []
    base_url = "https://www.yellowpages.ca/search/si/{page}/bookstores/vancouver"

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False, slow_mo=200)
        page = browser.new_page()

        for page_num in range(1, 3):  # scrape first 2 pages; increase range for more
            print(f"\n--- Scraping results page {page_num} ---")
            page.goto(base_url.format(page=page_num), wait_until="networkidle")

            # Wait for name links to appear
            page.wait_for_selector("a.listing__name--link", timeout=60000)

            name_links = page.query_selector_all("a.listing__name--link")

            for link in name_links:
                name = link.inner_text().strip()
                detail_href = link.get_attribute("href")
                detail_url = f"https://www.yellowpages.ca{detail_href}" if detail_href else None

                # Get phone from the same listing card
                phone = None
                parent_article = link.query_selector("xpath=ancestor::article")
                if parent_article:
                    phone_el = parent_article.query_selector(".mlr__item--phone")
                    if phone_el:
                        phone = phone_el.inner_text().strip()

                email = None
                website_url = None

                # Visit detail page
                if detail_url:
                    try:
                        detail_page = browser.new_page()
                        detail_page.goto(detail_url, wait_until="networkidle")

                        # Try to get website link from detail page
                        website_link_el = detail_page.query_selector("a[href^='http']")
                        if website_link_el:
                            candidate_url = website_link_el.get_attribute("href")
                            if candidate_url and "yellowpages.ca" not in candidate_url:
                                website_url = candidate_url

                        # Visit website to find email
                        if website_url:
                            try:
                                biz_page = browser.new_page()
                                biz_page.goto(website_url, timeout=15000)
                                page_text = biz_page.content()
                                email = extract_email_from_text(page_text)
                                biz_page.close()
                            except Exception as e:
                                print(f"  Could not scrape website for {name}: {e}")

                        detail_page.close()
                    except Exception as e:
                        print(f"  Could not open detail page for {name}: {e}")

                all_data.append({
                    "name": name,
                    "phone": phone,
                    "email": email,
                    "website": website_url
                })

                print(f"Scraped: {name} | {phone} | {email} | {website_url}")

            time.sleep(2)  # polite delay between pages

        browser.close()

    # Save to CSV
    with open("bookstores1.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["name", "phone", "email", "website"])
        writer.writeheader()
        writer.writerows(all_data)

    print("\n✅ Scraping complete. Data saved to bookstores.csv")

if __name__ == "__main__":
    scrape_yellowpages()