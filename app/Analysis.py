# C:\Users\Thabiso\TradeFusion-AI\app\Analysis.py

from typing import Dict, Any
from app.services.candlestick_signal_service import CandlestickSignalService
from app.services.candlestick_scanner import CandlestickPatternScanner


class AnalysisEngine:
    """Analyzes candlestick signals and generates text overlays for screen recording."""

    def __init__(self):
        self.signal_service = CandlestickSignalService()
        self.scanner = CandlestickPatternScanner()

    def get_screen_commentary(self, symbol: str = "EUR/USD", interval: str = "15min") -> Dict[str, Any]:
        """
        Evaluates current candlestick patterns and formats commentary for visual overlays.
        """
        try:
            signals = self.signal_service.analyze_signals(symbol=symbol, interval=interval)
            
            consensus = signals.get("consensus_signal", "NEUTRAL")
            detected = signals.get("detected_signals", [])
            last_close = signals.get("last_close", 0.0)

            # Build readable overlay comments
            if detected:
                top_pattern = detected[0]
                pattern_comment = f"Pattern: {top_pattern['pattern_name']} ({top_pattern['bias']})"
            else:
                pattern_comment = "Pattern: No distinct pattern formed"

            main_comment = f"[{symbol} {interval}] Signal: {consensus} | Close: {last_close}"

            return {
                "status": "success",
                "main_comment": main_comment,
                "pattern_comment": pattern_comment,
                "consensus": consensus,
                "raw_signals": signals
            }
        except Exception as e:
            return {
                "status": "error",
                "main_comment": f"Analysis Error: {str(e)}",
                "pattern_comment": "Check API Key & Network Connection",
                "consensus": "NEUTRAL"
            }


if __name__ == "__main__":
    analyst = AnalysisEngine()
    print(analyst.get_screen_commentary("EUR/USD"))