#!/bin/bash
# Android build from a mirrored copy, so the laptop project never has to switch platform
A="E:/Android/SnowFightBuild"; P="C:/Users/you/Documents/KythosArena/unity/SnowFight"; mkdir -p "$A"
for d in Assets Packages ProjectSettings; do MSYS_NO_PATHCONV=1 robocopy "$P/$d" "$A/$d" /MIR /NFL /NDL /NJH /NJS /NP >/dev/null; done
DRAFT=; if [ "$1" = draft ]; then DRAFT=-draftsong; cp C:/Users/you/Documents/KythosArena/unity/draft_music/lobby_song_DRAFT_not_for_store.ogg "$A/Assets/Game/Audio/Resources/sfx/music_lobby_song_draft.ogg"; fi      # only for Smit's own phone; the next normal build removes it again
"/c/Program Files/Unity/Hub/Editor/6000.7.1f1/Editor/Unity.exe" -batchmode -quit -projectPath "$A" -buildTarget Android -executeMethod SnowFight.EditorTools.Setup.Apk $DRAFT -logFile "$A/build.log"; echo "exit $?"
grep -nE "error CS|Exception:|Shader error|BUILD |FAILURE|error:|What went wrong|CommandInvokationFailure" "$A/build.log" | sort -u -k2 | head -20; ls -la "$A/Build"/*.apk
