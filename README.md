# Mic Signal Checker

A free, open source Chrome extension for checking microphone input before and during recording or live streaming. Audio analysis and sample playback run locally in the browser. No account, server, or API key is required.

## Features

- Select a microphone and view live RMS and peak levels in dBFS.
- Get warnings for low input, silence, high levels and clipping.
- See possible gaps in the signal. Natural speech pauses can also trigger these warnings.
- Record, replay and download a microphone sample.
- Keep the monitor tab open while using your recording or streaming application.

## Install

1. Download the repository using **Code → Download ZIP**, then extract it.
2. Open `chrome://extensions` in Chrome.
3. Enable **Developer mode**, select **Load unpacked**, and choose the `extension` folder inside the extracted repository.
4. Pin Mic Signal Checker from the extensions menu and click its icon.
5. Select **Start monitoring** and allow microphone access. Speak normally and check the meter.

The extension is distributed as source for unpacked installation. It is not currently listed in the Chrome Web Store.

## Check a recording or stream

Select the same microphone used by your recording application. Start monitoring, speak at your usual level and check the status. Use **Record sample**, then **Finish recording** to listen with headphones. You can download the sample if desired.

Keep the tab open during your session. Some operating systems or devices may prevent simultaneous microphone access. If that happens, check your application and device settings.

## What the readings mean

RMS estimates average input level and peak shows the highest sample level in each interval. Clipping indicates samples near full scale. Possible gaps are near-zero runs amid recent signal activity and are only a heuristic. A healthy level does not establish speech clarity or the absence of background noise. Listen to a sample to assess these.

This extension checks its own microphone input. It cannot inspect the final OBS, Zoom, Meet or YouTube stream, detect network packet loss, or guarantee what listeners receive. Application processing, mixing and encoding may change the sound. Use the recording application's own monitoring or a private stream check to assess the final output.

## Privacy

Microphone access starts only when you select **Start monitoring**. Audio is processed locally. Samples remain in memory until the tab closes unless you download them. No audio is sent to a server. Stop monitoring to release the microphone.

## Development

The extension uses plain HTML, CSS and JavaScript. Load the `extension` folder unpacked in Chrome and reload it from `chrome://extensions` after changes. The AudioWorklet in `meter-worklet.js` computes signal statistics. Browser support requires a Chromium version with AudioWorklet and microphone capture support.

## License

MIT. See [LICENSE](LICENSE).
