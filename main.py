from curl_cffi import requests as curl_requests
import time
import random
import pandas as pd


AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Safari/605.1.15",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:118.0) Gecko/20100101 Firefox/118.0",
]


class NBAStatsClient:
    BASE_URL = "https://stats.nba.com/stats/"

    def __init__(
        self,
        impersonate: str = "chrome120",
        timeout: int = 10,
        retries: int = 5,
        backoff: int = 2,
    ):
        # One session, one TLS fingerprint, one UA per run
        self.session = curl_requests.Session(impersonate=impersonate)
        self.timeout = timeout
        self.retries = retries
        self.backoff = backoff

        self.user_agent = random.choice(AGENTS)
        self.headers = self._make_headers(self.user_agent)

    def _make_headers(self, ua: str) -> dict:
        return {
            "User-Agent": ua,
            "Referer": "https://www.nba.com/",
            "Origin": "https://www.nba.com",
            "Accept": "application/json, text/plain, */*",
            "Accept-Language": "en-US,en;q=0.9",
            "Accept-Encoding": "gzip, deflate, br",
            "Connection": "keep-alive",
            "Device-Memory": "8",
            "Dpr": "1",
            "Viewport-Width": "1920",
        }

    def _is_blocked(self, response) -> bool:
        ct = response.headers.get("Content-Type", "")
        if "application/json" not in ct:
            return True
        if len(response.content) < 50:
            return True
        if b"Content Unavailable" in response.content:
            return True
        return False

    def _get_json(self, endpoint: str, params: dict) -> dict:
        url = self.BASE_URL + endpoint

        for attempt in range(1, self.retries + 1):
            try:
                print(f"Attempt {attempt} with UA: {self.user_agent}")

                resp = self.session.get(
                    url,
                    headers=self.headers,
                    params=params,
                    timeout=self.timeout,
                )

                if resp.status_code != 200:
                    print(f"⚠️ Status {resp.status_code}, retrying...")
                    raise Exception("Bad status code")

                if self._is_blocked(resp):
                    print("🚫 Blocked/invalid response detected. Retrying...")
                    raise Exception("Blocked response")

                return resp.json()

            except Exception as e:
                print(f"Error: {e}")

                if attempt == self.retries:
                    print("❌ Out of retries. Giving up.")
                    raise

                sleep_time = self.backoff ** attempt
                print(f"⏳ Waiting {sleep_time} seconds before retry...")
                time.sleep(sleep_time)

        raise RuntimeError("Unexpected failure in _get_json")

    def get_player_stats(
        self,
        season: str = "2024-25",
        season_type: str = "Regular Season",
        per_mode: str = "PerGame",
    ) -> pd.DataFrame:
        params = {
            "Season": season,
            "SeasonType": season_type,
            "PerMode": per_mode,
            "MeasureType": "Base",
            "PlusMinus": "N",
            "PaceAdjust": "N",
            "Rank": "N",
            "Outcome": "",
            "Location": "",
            "Month": "0",
            "SeasonSegment": "",
            "DateFrom": "",
            "DateTo": "",
            "OpponentTeamID": "0",
            "VsConference": "",
            "VsDivision": "",
            "GameSegment": "",
            "Period": "0",
            "ShotClockRange": "",
            "LastNGames": "0",
        }

        data = self._get_json("leaguedashplayerstats", params)
        rs = data["resultSets"][0]
        headers = rs["headers"]
        rows = rs["rowSet"]
        return pd.DataFrame(rows, columns=headers)


if __name__ == "__main__":    
        client = NBAStatsClient(impersonate="chrome120")       
        df = client.get_player_stats(season="2024-25", season_type="Regular Season")
        print(df.head())