import os
import time
import threading
import tkinter as tk
import cv2
import mss
import numpy as np

# Import your analysis engine
try:
    from app.Analysis import AnalysisEngine
except ImportError:
    # Fallback dummy class if imported outside project root
    class AnalysisEngine:
        def get_screen_commentary(self, symbol="EUR/USD", interval="15min"):
            return {
                "main_comment": f"[{symbol} {interval}] Signal: NEUTRAL | Close: 0.0000",
                "pattern_comment": "Pattern: Standby / Scanning...",
                "consensus": "NEUTRAL"
            }


class RegionSelector:
    """Semi-transparent full-screen canvas for dragging a Snipping Tool selection box."""

    def __init__(self):
        self.root = tk.Tk()
        self.root.attributes("-alpha", 0.3)
        self.root.attributes("-fullscreen", True)
        self.root.config(cursor="cross")
        self.root.attributes("-topmost", True)

        self.canvas = tk.Canvas(self.root, cursor="cross", bg="gray")
        self.canvas.pack(fill="both", expand=True)

        self.canvas.bind("<ButtonPress-1>", self.on_button_press)
        self.canvas.bind("<B1-Motion>", self.on_move_press)
        self.canvas.bind("<ButtonRelease-1>", self.on_button_release)

        self.start_x = None
        self.start_y = None
        self.rect = None
        self.selected_region = None

    def on_button_press(self, event):
        self.start_x = event.x
        self.start_y = event.y
        self.rect = self.canvas.create_rectangle(
            self.start_x,
            self.start_y,
            self.start_x + 1,
            self.start_y + 1,
            outline="red",
            width=3,
            fill="white",
        )

    def on_move_press(self, event):
        cur_x, cur_y = (event.x, event.y)
        self.canvas.coords(self.rect, self.start_x, self.start_y, cur_x, cur_y)

    def on_button_release(self, event):
        end_x = event.x
        end_y = event.y

        x1 = min(self.start_x, end_x)
        y1 = min(self.start_y, end_y)
        x2 = max(self.start_x, end_x)
        y2 = max(self.start_y, end_y)

        width = x2 - x1
        height = y2 - y1

        if width > 10 and height > 10:
            self.selected_region = {
                "top": int(y1),
                "left": int(x1),
                "width": int(width),
                "height": int(height),
            }
        self.root.destroy()

    def get_region(self):
        self.root.mainloop()
        return self.selected_region


class RegionBorderOverlay:
    """Draws a hollow red border window directly over the selected recording region on screen."""

    def __init__(self, region):
        self.region = region
        self.root = tk.Tk()
        self.root.overrideredirect(True)
        self.root.attributes("-topmost", True)

        # Position window over the region
        x = region["left"]
        y = region["top"]
        w = region["width"]
        h = region["height"]

        self.root.geometry(f"{w}x{h}+{x}+{y}")
        self.root.config(bg="red")
        self.root.wm_attributes("-transparentcolor", "black")

        canvas = tk.Canvas(self.root, bg="black", highlightthickness=0)
        canvas.pack(fill="both", expand=True)

        # Draw red border frame
        canvas.create_rectangle(0, 0, w, h, outline="red", width=4)

    def run(self):
        self.root.mainloop()

    def close(self):
        self.root.destroy()


class RecordingControlPanel:
    """Floating toolbar widget with action buttons and live feed window controls."""

    def __init__(self, recorder):
        self.recorder = recorder
        self.root = tk.Tk()
        self.root.title("Recorder Controls")
        self.root.attributes("-topmost", True)
        
        # Position panel next to screen edge
        self.root.geometry("300x90+30+30")
        self.root.resizable(False, False)
        self.root.configure(bg="#1e1e1e")

        self.lbl_status = tk.Label(
            self.root,
            text="Status: READY",
            fg="#00FF00",
            bg="#1e1e1e",
            font=("Segoe UI", 10, "bold"),
        )
        self.lbl_status.pack(pady=5)

        btn_frame = tk.Frame(self.root, bg="#1e1e1e")
        btn_frame.pack()

        self.btn_toggle = tk.Button(
            btn_frame,
            text="▶ Start",
            bg="#28a745",
            fg="white",
            font=("Segoe UI", 9, "bold"),
            width=10,
            command=self.toggle_recording,
        )
        self.btn_toggle.pack(side="left", padx=5)

        self.btn_stop = tk.Button(
            btn_frame,
            text="⏹ Stop & Save",
            bg="#dc3545",
            fg="white",
            font=("Segoe UI", 9, "bold"),
            width=12,
            command=self.stop_recording,
        )
        self.btn_stop.pack(side="left", padx=5)

    def toggle_recording(self):
        self.recorder.is_recording = not self.recorder.is_recording
        if self.recorder.is_recording:
            self.lbl_status.config(text="Status: RECORDING...", fg="#FF3333")
            self.btn_toggle.config(text="⏸ Pause", bg="#ffc107", fg="black")
        else:
            self.lbl_status.config(text="Status: PAUSED", fg="#ffc107")
            self.btn_toggle.config(text="▶ Resume", bg="#28a745", fg="white")

    def stop_recording(self):
        self.recorder.stop_requested = True
        self.lbl_status.config(text="Status: SAVING...", fg="#FFFFFF")
        self.root.after(500, self.root.destroy)

    def run(self):
        self.root.mainloop()


class CleanRegionRecorder:

    def __init__(self, output_filename="chart_record.mp4", fps=20.0, symbol="EUR/USD"):
        self.output_filename = output_filename
        self.fps = fps
        self.symbol = symbol
        self.is_recording = False
        self.stop_requested = False
        self.region = None
        self.border_overlay = None
        self.analyst = AnalysisEngine()

    def start(self):
        print("\n" + "=" * 60)
        print(" SNIPPING TOOL REGION RECORDER INITIALIZED")
        print(" Drag your mouse across the XM chart area you want to record.")
        print("=" * 60 + "\n")

        # Step 1: Select crop box
        selector = RegionSelector()
        self.region = selector.get_region()

        if not self.region:
            print("Selection cancelled.")
            return

        # Ensure width and height are even numbers
        self.region["width"] -= self.region["width"] % 2
        self.region["height"] -= self.region["height"] % 2

        print(
            f"Region locked: {self.region['width']}x{self.region['height']} at ({self.region['left']}, {self.region['top']})"
        )

        # Step 2: Show Red Overlay Frame around the selected region
        overlay_thread = threading.Thread(target=self._launch_overlay, daemon=True)
        overlay_thread.start()

        # Step 3: Run video capture thread and live preview window
        capture_thread = threading.Thread(target=self._record_loop, daemon=True)
        capture_thread.start()

        # Step 4: Launch Floating Controls Panel
        control_panel = RecordingControlPanel(self)
        control_panel.run()

        capture_thread.join()
        cv2.destroyAllWindows()
        print(f"\nSUCCESS: Video saved to -> {os.path.abspath(self.output_filename)}")

    def _launch_overlay(self):
        self.border_overlay = RegionBorderOverlay(self.region)
        self.border_overlay.run()

    def _record_loop(self):
        width = self.region["width"]
        height = self.region["height"]

        fourcc = cv2.VideoWriter_fourcc(*"mp4v")
        out = cv2.VideoWriter(self.output_filename, fourcc, self.fps, (width, height))

        window_name = "Live Selected Region View"
        cv2.namedWindow(window_name, cv2.WINDOW_NORMAL)
        
        # Position preview window outside the captured region (bottom-right offset)
        cv2.moveWindow(window_name, self.region["left"] + width + 20, self.region["top"])
        cv2.resizeWindow(window_name, int(width * 0.75), int(height * 0.75))

        # Initial commentary fetch
        commentary = self.analyst.get_screen_commentary(symbol=self.symbol)
        last_analysis_time = time.time()
        analysis_refresh_rate = 10  # Seconds between API re-evaluations

        with mss.MSS() as sct:
            while not self.stop_requested:
                start_time = time.time()

                # Refresh pattern analysis periodically in background loop
                if time.time() - last_analysis_time > analysis_refresh_rate:
                    commentary = self.analyst.get_screen_commentary(symbol=self.symbol)
                    last_analysis_time = time.time()

                # Capture frame from the selected bounding box
                sct_img = sct.grab(self.region)
                frame = np.array(sct_img)
                frame = cv2.cvtColor(frame, cv2.COLOR_BGRA2BGR)

                # Determine HUD box and text colors based on signal
                consensus = commentary.get("consensus", "NEUTRAL")
                if consensus == "BUY":
                    theme_color = (0, 200, 0)      # Green for Buy
                elif consensus == "SELL":
                    theme_color = (0, 0, 220)      # Red for Sell
                else:
                    theme_color = (255, 165, 0)    # Orange for Neutral

                # -------------------------------------------------------------
                # Draw Candlestick Analysis Overlay Box directly on the Frame
                # -------------------------------------------------------------
                rec_frame = frame.copy()

                # Background box
                cv2.rectangle(rec_frame, (10, 10), (min(550, width - 10), 80), (20, 20, 20), -1)
                cv2.rectangle(rec_frame, (10, 10), (min(550, width - 10), 80), theme_color, 2)

                # Status recording indicator
                if self.is_recording:
                    cv2.circle(rec_frame, (25, 28), 5, (0, 0, 255), -1)

                # Render Main Consensus Line
                cv2.putText(
                    rec_frame,
                    commentary.get("main_comment", "Analyzing..."),
                    (40, 33),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.55,
                    (255, 255, 255),
                    2,
                )

                # Render Pattern Commentary Line
                cv2.putText(
                    rec_frame,
                    commentary.get("pattern_comment", "Scanning..."),
                    (40, 63),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.5,
                    theme_color,
                    2,
                )

                # Send frame to video file when recording is active
                if self.is_recording:
                    out.write(rec_frame)

                # Show live preview frame inside its own dedicated window
                cv2.imshow(window_name, rec_frame)
                cv2.waitKey(1)

                elapsed = time.time() - start_time
                sleep_time = max(0, (1.0 / self.fps) - elapsed)
                time.sleep(sleep_time)

        out.release()


if __name__ == "__main__":
    recorder = CleanRegionRecorder(symbol="EUR/USD")
    recorder.start()