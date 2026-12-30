class SignalMeter extends AudioWorkletProcessor {
  constructor() {
    super();
    this.count = 0;
    this.energy = 0;
    this.peak = 0;
    this.clips = 0;
    this.zeros = 0;
    this.frames = 0;
    this.longestZero = 0;
    this.target = Math.round(sampleRate / 10);
  }
  process(inputs) {
    const channel = inputs[0]?.[0];
    if (!channel) return true;
    for (const sample of channel) {
      const a = Math.abs(sample);
      this.energy += sample * sample;
      this.peak = Math.max(this.peak, a);
      if (a >= 0.99) this.clips++;
      this.zeros = a < 0.00001 ? this.zeros + 1 : 0;
      this.longestZero = Math.max(this.longestZero, this.zeros);
      this.count++;
      if (this.count >= this.target) {
        this.port.postMessage({
          rms: Math.sqrt(this.energy / this.count),
          peak: this.peak, clips: this.clips,
          zeroMs: this.longestZero * 1000 / sampleRate
        });
        this.count = this.energy = this.peak = this.clips = this.longestZero = 0;
      }
    }
    return true;
  }
}
registerProcessor("signal-meter", SignalMeter);
