@echo off
setlocal
cd /d "%~dp0backend"
call uv sync --frozen || exit /b 1
cd /d "%~dp0frontend"
call pnpm install --frozen-lockfile || exit /b 1
call pnpm build || exit /b 1
