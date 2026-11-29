@echo off
cd /d "%~dp0.."
git config core.hooksPath .githooks
echo [SENTINEL AI] Git post-merge hook enabled (.githooks).
