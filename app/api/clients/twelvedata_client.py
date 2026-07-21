import os
import requests
from typing import Dict, Any, Optional
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()


class TwelveDataClient:
    """Client wrapper for interacting with the Twelve Data REST API."""

    BASE_URL = "https://api.twelvedata.com"
    API_VERSION = "v1"

    def __init__(self, api_key: Optional[str] = None):
        self.api_key = api_key or os.getenv("TWELVEDATA_API_KEY")
        if not self.api_key:
            raise ValueError(
                "Twelve Data API key is required. Make sure TWELVEDATA_API_KEY is defined in .env"
            )

    def _get(self, endpoint: str, params: Dict[str, Any]) -> Dict[str, Any]:
        """Helper method to send GET requests to Twelve Data."""
        params["apikey"] = self.api_key
        url = f"{self.BASE_URL}/{endpoint}"
        response = requests.get(url, params=params)
        response.raise_for_status()
        return response.json()

    def get_time_series(
        self, symbol: str, interval: str = "1min", outputsize: int = 30
    ) -> Dict[str, Any]:
        """Fetch OHLC time series data for a given symbol."""
        params = {
            "symbol": symbol,
            "interval": interval,
            "outputsize": outputsize,
        }
        return self._get("time_series", params)

    def get_quote(self, symbol: str) -> Dict[str, Any]:
        """Fetch real-time quote data for a given symbol."""
        return self._get("quote", {"symbol": symbol})


if __name__ == "__main__":
    client = TwelveDataClient()

    # Display API Base URL and Version
    print(f"Base URL: {client.BASE_URL}")
    print(f"API Version: {client.API_VERSION}")

    # Test the connection
    data = client.get_quote("EUR/USD")
    print("Fetched Quote:", data)