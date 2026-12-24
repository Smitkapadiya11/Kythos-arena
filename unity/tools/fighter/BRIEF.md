# Building a fighter from its character sheet (Snow Fight, Unity mobile game)

Goal: a near photo-real fighter that clearly matches its sheet, for a phone game (max ~38,000 triangles, 3072x2048 atlas, 1024 hair texture).
Bolt is finished and is the reference for quality and method. Look at `unity/pictures/bolt_new_2.jpg` first.

Paths (K = C:/Users/you/Documents/KythosArena)
- Bolt's builder: K/unity/tools/fighter/{build,head,bake,assemble}.py, preview.sh. DO NOT change these files.
- Make your own copy: K/unity/tools/fighter/<name>/ (name = tank, moss, zipp, nova or pike) and edit that. Work output: K/unity/work/<name>/.
- Sheets: K/unity/sheets/<name>_body.png, _head.png, _hand.png (cleaned, drawings of a fictional game character).
- Skeleton (must stay exactly as it is, all animation depends on it): K/unity/old_look/fighters/<game id>.fbx.
  Game ids: tank=tanko, moss=mossbot, zipp=zipp, nova=glimmer, pike=pincer.
- Naked body, eyes, shoes with skin weights (right sex and size per fighter): K/models/h_<game id>.glb. `dump.py` in
  C:/Users/you/AppData/Local/Temp/claude/s/131682019290/scratchpad made base_male.npz from h_bolt.glb: copy it into your
  folder, print the object names in your .glb and adapt it to write your own base.npz (mesh names differ per fighter).
- Blender: "/c/Program Files/Blender Foundation/Blender 5.3/blender.exe" -b --factory-startup -P script.py -- args.  Python 3.11 with cv2, numpy, scipy.

Method (read Bolt's scripts, they are dense): measure the sheet (px per metre, centre of the front, side and back figure, rows of
eyes, collar, waist, crotch, knees, soles), clothing layers as lofts around the skeleton with skin weights, MakeHuman head warped by
RBF to face landmarks measured on the head sheet, colours projected from front, side and back sheets into one atlas, plus normal map
and material map (cv2 order: B = hair, G = gold/metal, R = skin), hair as strand cards (second material "hair") over a dark cap, "blink" shape key.
The body in the sheet faces the viewer: image right = the fighter's left = +X; Blender fighter faces -Y, z up, metres.
Scale the figure to the skeleton in the .fbx (its joints decide), not the other way round.

Output that the game needs, made by your own copy of install.sh but written to K/unity/work/<name>/out/ ONLY:
<game id>.fbx (exported like Bolt: FBX_SCALE_ALL, same skeleton and bone names, material slots body then hair, "blink" key),
h_<id>_<id>_tex.jpg, _nrm.jpg, _mat.png, _hair.png. I copy them into Unity myself.
Also a portrait K/unity/work/<name>/out/port_<id>.png: 512x512, transparent background, head and chest, lit nicely.

Rules
- Do NOT open Unity, do NOT touch K/unity/SnowFight or K/repo. Do not start other agents. Do not delete anything you did not create. Costs nothing: no paid or online generators.
- No personal details anywhere, no names of AI models in files.
- Check with your own eyes: render previews (front, side, back, face, hand, arms raised, knee bent) and compare next to the sheet. Fix what looks wrong:
  holes, seams that split when the body bends, sheet background colour on the model, stretched textures, hard hairline, collar floating, skin showing through cloth.
- Work to the clock: get a complete first version into out/ within about 40 minutes, then improve the worst things. Keep image views small (montages) and replies short.
- Natural standing body: shoulders, waist, arms and legs in human proportion, as on the sheet. Faces matter most, then the silhouette of the clothes, then details.
- End with: what is in out/, triangle count, what still looks wrong.
