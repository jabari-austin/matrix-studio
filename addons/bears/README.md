# Chicago Bears for Matrix Studio

This add-on is for the Matrix Studio build with /opt/matrix-display/player.py,
program.py, views.py and the matrix-studio account on your Pi Zero W.
It needs Python 3.11+, Pillow and working internet on the Pi.

## Install

Install Matrix Studio first. Then connect over SSH as matrix and run:

    cd ~/matrix-studio/addons/bears
    bash install.sh

Run this once. The installer stages and checks its integration, backs up
the changed files in /opt/before-bears.XXXXXX, starts the score worker and
restarts Studio. If the panel was running, it restarts too, including the
existing boot animation. The player and weather boot settings stay unchanged.

Refresh Studio, choose Chicago Bears to preview it, turn its switch on,
set the seconds and Apply changes. Pin screen keeps the game on the display.
Resume returns to the playlist. Chicago is orange, the opponent is light blue.
Away is above home in portrait and on the left in landscape. Kickoff uses the
Pi time zone. ESPN's game clock is a snapshot, not a running local timer.

## How it works

bears.py fetches ESPN's unofficial public team schedule and weekly scoreboard.
It prefers live games, keeps a final until 16 hours after kickoff, then looks
for the next matchup. Outside the season it may retain the last available
final. It polls every 60 seconds during games and from 30 minutes before
kickoff, and about hourly otherwise. Data can be delayed. Service changes
at ESPN could require parser updates. No API key or paid subscription.
https://site.api.espn.com/apis/site/v2/sports/football/nfl/teams/chi/schedule
https://site.api.espn.com/apis/site/v2/sports/football/nfl/scoreboard

matrix-bears.service writes only to /run/matrix-bears/game.json in RAM.
The player and dashboard read the same file. STALE means an update is overdue.
OFFLINE means there is no usable cache. During live games, a snapshot is
marked stale after 150 seconds and discarded after 30 minutes. The worker
backs off after network errors. A spot in the Studio playlist is added in
memory so existing saved screens and artwork are preserved.

## Diagnostics

    systemctl status matrix-bears --no-pager
    journalctl -u matrix-bears -n 20 --no-pager
    cat /run/matrix-bears/game.json

Hide the screen using Studio. To stop polling too, run
sudo systemctl disable --now matrix-bears
To resume polling, run sudo systemctl enable --now matrix-bears

After setting up a new card, reinstall this add-on after restoring the
base application and before restoring saved playlists containing the Bears row.
