#!/bin/bash
# Gives your phone a link to reach this Mac's backend (copy the https://....trycloudflare.com link).
command -v cloudflared >/dev/null || brew install cloudflared
cloudflared tunnel --url http://localhost:8000
