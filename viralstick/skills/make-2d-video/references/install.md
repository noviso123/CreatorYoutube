# Installing the studio (once per machine or workspace)

The studio is a small Node + Python toolkit that lives in this repo at `viralstick/` (renderer, engine, tools, audio, the `examples/reaction-time` reference project). It is already installed — do not copy anything. The studio needs `node_modules`, projects and renders next to it, so run everything from inside `viralstick/`.

## 1. Locate the studio
- The studio is `viralstick/` at the repo root (it used to ship as a copy in `kit/` inside this skill — that copy was removed in 2026-12-05; `viralstick/` is now the only copy). Stage commands (`new-video`, `video-styles`, `render-video`, `video-sound`) reach it at `../` from their own base directory (`skills/<stage>/` → `viralstick/`).
- If the path is unclear, search for it: `find / -path "*viralstick/render.mjs" 2>/dev/null | head -1` (Linux/macOS/Cowork VM), or `Get-ChildItem -Recurse -Filter render.mjs -Path $HOME | Select-Object -First 1` (PowerShell).

## 2. Choose the workspace
- Use this repo checkout as the workspace. `viralstick/` is already there.
- If `viralstick/` exists with `render.mjs` inside, it's already installed. Skip to step 4 (doctor), and never overwrite the user's `projects/` folder.
- The studio is already installed at `viralstick/` — do not copy anything. If `viralstick/` is missing `render.mjs`, the repo checkout is incomplete: re-clone it instead of copying from anywhere else.
- Run `python tools/verify_kit.py` inside `viralstick/`. It must report 29/29. If anything is missing or mismatched, re-clone the repo (do not copy files from anywhere else).

## 3. Install dependencies
Tell the user, in one short list, what is being installed and why: ffmpeg (video/audio encoding), Node.js packages (renderer, Three.js, fonts), a headless Chromium (draws the frames), and numpy, scipy and faster-whisper (sound synthesis and timestamps).

| Need | Windows | macOS | Linux |
|---|---|---|---|
| ffmpeg + ffprobe | `winget install --id Gyan.FFmpeg -e` (then open a new terminal) | `brew install ffmpeg` | `sudo apt-get install -y ffmpeg` |
| Node.js ≥ 18 | `winget install OpenJS.NodeJS.LTS` | `brew install node` | nodesource or distro package |
| Python ≥ 3.9 | python.org installer | `brew install python` | distro package |
| JS packages | `npm install` (inside viralstick) | same | same |
| Headless Chromium | `npx playwright install chromium` | same | same (`npx playwright install-deps chromium` if libraries are missing) |
| Python packages | `python -m pip install numpy scipy faster-whisper` | same | add `--break-system-packages` on managed Pythons |

## 4. Check and self-test
1. `python tools/doctor.py`. Use `python3` where `python` isn't Python 3, and `py -3` on some Windows setups. Repeat until every line is OK. `python tools/doctor.py --install` runs the npm, playwright and pip fixes automatically.
2. Self-test: `node render.mjs --project examples/reaction-time --sheet --scale 0.3`. It should write `examples/reaction-time/build/sheets/sheet_01.png` with 14 finished frames (café scenes, giant faces, a 3D orbit, blueprint charts, a title card) and print no errors. Open the PNG to confirm, then delete `examples/reaction-time/build/`.
3. Whisper downloads its model the first time it runs (~75 MB for `base`, ~500 MB for `small`). That needs internet access to huggingface.co.

## Notes
- On Linux servers and the Cowork VM there's no GPU. Chromium uses SwiftShader automatically (`--gl swiftshader` is the Linux default), so everything works, just slower.
- Disk: ~600 MB for node_modules + Chromium, plus renders (a 10-minute 1080p video is ~150–300 MB).
- Updating: update the repo checkout (`git pull`). It never touches `projects/`, so the user's videos are safe. Custom styles added to `engine/styles.js` would need re-adding, so check first.
