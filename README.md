# clipforge-shorts

Automatic US gaming YouTube Shorts dry-run engine (with future streamer/VOD clipping campaign support).

## How It Works
1. Picks lane (Roblox 45, Minecraft 30, Fortnite 15, Facts 10, no GTA). Topic is generated fresh by AI each run; seed list is only a fallback.
2. Searches & downloads a matching gameplay segment (yt-dlp across platforms, topic must match title).
3. Voiceover with Kokoro-82M (am_michael, Edge fallback) + word timings.
4. Renders 1080x1920 final.mp4 + 3 frames, landscape clip uncropped on black canvas.
5. Writes output/report.md and sends Telegram status.

## Forking & Secrets
Secrets are not copied to forks.
- Dry-run (4): GEMINI_API_KEY, GROQ_API_KEY, TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID
- Upload (3, later): YOUTUBE_CLIENT_ID, YOUTUBE_CLIENT_SECRET, YOUTUBE_REFRESH_TOKEN

## License & Credit
AGPL-3.0. Keep credit line from ATTRIBUTION.md in every description and report.md.
