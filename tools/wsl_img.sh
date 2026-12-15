#!/bin/bash
# Read-only debugfs helper for the nande image. Args: <debugfs command>
IMG="/mnt/c/Users/dengt/Documents/ChatGPT/gamegaer micro 刷机/backups/retro-nightly-20261212-010343/nande.img"
debugfs -R "$1" "$IMG" 2>&1
