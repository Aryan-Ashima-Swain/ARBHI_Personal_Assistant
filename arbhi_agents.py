import urllib.request
import xml.etree.ElementTree as ET
import json
import os
import yfinance as yf

# ==========================================
# AGENT-1: MAIL ASSISTANT
# ==========================================
class MailAgent:
    def __init__(self, config_file: str = "arbhi_mail_config.json"):
        self.config_file = config_file

    def get_mail_summary(self) -> str:
        """Reads recent emails via IMAP if configured, else returns mock emails with setup instructions."""
        if os.path.exists(self.config_file):
            try:
                with open(self.config_file, "r") as f:
                    cfg = json.load(f)
                import imaplib
                import email
                
                mail = imaplib.IMAP4_SSL(cfg.get("imap_server", "imap.gmail.com"))
                mail.login(cfg["email"], cfg["password"])
                mail.select("inbox")

                status, data = mail.search(None, "UNSEEN")
                mail_ids = data[0].split()[-5:] # Last 5 unread emails
                
                summaries = []
                for m_id in mail_ids:
                    _, msg_data = mail.fetch(m_id, "(RFC822)")
                    for response_part in msg_data:
                        if isinstance(response_part, tuple):
                            msg = email.message_from_bytes(response_part[1])
                            subject = msg["subject"]
                            sender = msg["from"]
                            summaries.append(f"From: {sender} | Subject: {subject}")
                mail.logout()
                if summaries:
                    return "Recent Unread Emails:\n" + "\n".join(summaries)
                return "No unread emails found in your inbox."
            except Exception as e:
                return f"[MAIL AGENT] Failed to connect to IMAP server: {e}"
        else:
            # Fallback mock inbox with setup guidance
            return (
                "[MAIL AGENT BRIEF]\n"
                "1. From: GitHub Notifications <notifications@github.com> | Subject: [Repository Alert] Security update\n"
                "2. From: Project Lead <lead@company.com> | Subject: Weekly Sync Agenda & Review\n"
                "3. From: Google Cloud <no-reply@cloud.google.com> | Subject: Monthly Usage Statement Available\n\n"
                "(To connect your real Gmail/Outlook inbox, configure IMAP details in arbhi_mail_config.json)."
            )

# ==========================================
# AGENT-2: NEWS AGGREGATOR
# ==========================================
class NewsAgent:
    def __init__(self):
        # Fixed topical feeds stay as fast-path shortcuts
        self.rss_feeds = {
            "world": "https://news.google.com/rss?hl=en-IN&gl=IN&ceid=IN:en",
            "technology": "https://feeds.feedburner.com/TechCrunch/",
            "business": "https://search.cnbc.com/rs/search/combinedrender?source=cnbcnews&titles=true&type=rss",
        }

    def fetch_rss_news(self, category: str = "world", limit: int = 5) -> str:
        key = category.strip().lower()
        if key in self.rss_feeds:
            url = self.rss_feeds[key]
            label = category
        else:
            # Treat anything else (a place, a topic, a person) as a live search query
            import urllib.parse
            q = urllib.parse.quote(category.strip())
            url = f"https://news.google.com/rss/search?q={q}&hl=en-IN&gl=IN&ceid=IN:en"
            label = category

        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=5) as resp:
                xml_data = resp.read()
            root = ET.fromstring(xml_data)

            headlines = []
            for item in root.findall(".//item")[:limit]:
                title = item.find("title")
                title_text = title.text if title is not None else "No Title"
                headlines.append(f"- {title_text}")

            if headlines:
                return f"Top {label} Headlines:\n" + "\n".join(headlines)
            return f"No headlines found for {label}."
        except Exception as e:
            return f"[NEWS AGENT ERROR] Could not fetch news: {e}"

# ==========================================
# AGENT-3: STOCK MARKET ASSISTANT
# ==========================================
class StockAgent:
    def get_stock_info(self, symbol_or_company: str) -> str:
        """Fetches live stock information globally using yfinance."""
        symbol_or_company = symbol_or_company.strip().upper()
        
        # Common company name mapping
        ticker_map = {
            "RELIANCE": "RELIANCE.NS",
            "TCS": "TCS.NS",
            "INFOSYS": "INFY.NS",
            "HDFC": "HDFCBANK.NS",
            "TATA": "TATAMOTORS.NS",
            "APPLE": "AAPL",
            "GOOGLE": "GOOGL",
            "MICROSOFT": "MSFT",
            "TESLA": "TSLA",
            "NVIDIA": "NVDA",
            "AMAZON": "AMZN"
        }
        
        ticker_symbol = ticker_map.get(symbol_or_company, symbol_or_company)
        if not ticker_symbol.endswith(".NS") and not ticker_symbol.endswith(".BO") and len(ticker_symbol) > 5:
            # Indian stock default fallback if not standard US ticker
            ticker_symbol = f"{symbol_or_company}.NS"

        try:
            ticker = yf.Ticker(ticker_symbol)
            fast_info = ticker.fast_info
            
            last_price = fast_info.get("lastPrice", None)
            prev_close = fast_info.get("previousClose", None)
            currency = fast_info.get("currency", "USD")
            
            if last_price is None:
                # Try fetching info dict
                info = ticker.info
                last_price = info.get("currentPrice") or info.get("regularMarketPrice")
                prev_close = info.get("previousClose")
                currency = info.get("currency", "USD")

            if last_price is None:
                return f"[STOCK AGENT] Could not retrieve live price for symbol '{symbol_or_company}'."

            change = last_price - prev_close if prev_close else 0
            change_pct = (change / prev_close * 100) if prev_close else 0
            direction = "+" if change >= 0 else "-"

            return (
                f"[STOCK MARKET REPORT: {ticker_symbol}]\n"
                f"Current Price: {last_price:.2f} {currency}\n"
                f"Change: {direction}{abs(change):.2f} ({change_pct:+.2f}%)\n"
                f"Previous Close: {prev_close:.2f} {currency}"
            )
        except Exception as e:
            return f"[STOCK AGENT ERROR] Failed to fetch data for '{symbol_or_company}': {e}"

# ==========================================
# MULTI-AGENT MANAGER ROUTER
# ==========================================
class AgentManager:
    def __init__(self):
        self.mail_agent = MailAgent()
        self.news_agent = NewsAgent()
        self.stock_agent = StockAgent()

    def run_agent(self, agent_name: str, query: str = "") -> str:
        agent_name = agent_name.lower()
        if "mail" in agent_name or "email" in agent_name:
            return self.mail_agent.get_mail_summary()
        elif "news" in agent_name:
            category = query if query else "World News"
            return self.news_agent.fetch_rss_news(category=category)
        elif "stock" in agent_name or "market" in agent_name:
            return self.stock_agent.get_stock_info(query)
        else:
            return f"Unknown agent '{agent_name}'. Available agents: mail, news, stock."

if __name__ == "__main__":
    mgr = AgentManager()
    print("Testing Mail Agent...")
    print(mgr.run_agent("mail"))
    print("\nTesting News Agent...")
    print(mgr.run_agent("news", "Technology"))
    print("\nTesting Stock Agent...")
    print(mgr.run_agent("stock", "AAPL"))
