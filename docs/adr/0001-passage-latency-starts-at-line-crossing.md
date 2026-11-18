# Passage latency starts at the approach-line crossing

The thesis limits end-to-end time to 2,000 ms per passage and justifies that budget with model processing times (YOLOv11m about 3 ms, PaddleOCR about 104 ms). Its revised Bab 4 starts the clock at "the first frame of the pass", but a vehicle can be in view for several seconds before it reaches the approach line, so timing from its first frame would fail the limit by geometry even when the system decides instantly. We therefore time passage latency from the frame in which the vehicle crosses the approach line to the dashboard showing its access decision. The worker reads the plate while the vehicle approaches, so this measures publishing, deciding and the dashboard refresh: the system's reaction, which is what the 2,000 ms budget is about.

## Consequences

- The Bab 4 text should say "the frame in which the vehicle crosses the approach line" rather than "the first frame of the pass", or the reported numbers will not match the stated method.
- Changing this definition later means recomputing every reported latency figure.
