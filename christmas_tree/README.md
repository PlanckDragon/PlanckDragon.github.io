# Galaxy Christmas tree

## See it
Double-click `website/index.html`. It needs an internet connection, because the 3D library (three.js) and the fonts load from the web. Chrome, Edge, Safari or Firefox with graphics acceleration works best.

Music is on by default. Most browsers hold sound back until the first tap or key press, and it then fades in.

## Put it online
Upload everything inside `website/` to any static host (GitHub Pages, Netlify, Vercel, your own server). There is nothing to build.

## Change things
| What | Where |
|---|---|
| Prizes, their wording and pictures | `PRIZES` near the end of `website/gift.html` |
| The holiday message | `<p class="note">` in `website/gift.html` |
| Timing of the opening (tree, star, lettering, gifts) | `const TL` in `website/index.html` |
| How often shooting stars come | `nextShower` in `website/index.html` |
| Music | `website/music.js` ("O Tannenbaum", traditional, synthesised) |

Each opened gift draws a prize at random with equal odds, in the visitor's browser. Opening another gift draws again, and nothing is recorded.

## Blender
`blender/galaxy-tree.blend` holds the full scene (Blender 5.3 or newer), with three cameras and a 300-frame turntable.
`blender/scene.py` builds that scene from code: `python3 scene.py` with the `bpy` package installed, or `blender --background --python scene.py`. It also writes `tree.glb` and `layout.json`, the geometry and placements used by the website.
`renders/` has the two finished images.
