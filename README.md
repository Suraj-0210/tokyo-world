# Tokyo World (Godot 4, web)

A multiplayer world game that opens from a link. Stage 1: a Tokyo avenue (Chuo-dori style) to explore with friends:
walk the pavements among pedestrians, drive a taxi or a kei van, chat, switch between golden hour, midday and night, and make it rain.

**Play locally**

    cd server && npm install && npm start        # http://localhost:3000

**Controls** — WASD move · Shift run · Space jump · mouse look (click to lock) · E get in / out of a car · V camera ·
1-4 emotes (wave, cheer, dance, sit) · T time of day · R rain · H horn · L headlights · Enter chat.
Phones: left thumb moves, drag the right side to look, buttons on the right.
**G** cycles graphics (Low / Medium / High), **F3** shows fps and render resolution. The start screen has the same choice;
*Auto* picks Low on phones and Medium on computers.

## Performance

* Graphics presets set the 3D resolution, shadow map and distance, MSAA, glow, how many pedestrians, cars, raindrops and night lamp lights there are, and the view distance.
* Adaptive resolution: when frames take longer than ~36 ms the 3D resolution drops (down to 50 %), and climbs back when there is room.
* Pedestrians: full animation within 18 m, every third frame up to 75 m, hidden beyond; crowd bodies skip the small face meshes.
* The sky lighting is only rebuilt when the sky really changes (time of day, or rain in coarse steps).
* Small street props, traffic and signs stop drawing beyond 140-220 m; flat things (roads, paint, shop glass, signs) cast no shadows.

## What it is built with

| Part | How |
|---|---|
| Engine | **Godot 4.8**, Compatibility renderer, exported to the web (no threads, so no special hosting headers are needed) |
| Physics | **Jolt Physics** (Godot's built-in Jolt): the drivable cars are `VehicleBody3D` with sprung wheels; buildings, poles, railings are colliders |
| Navigation | **Recast** (Godot's navigation server): a navmesh of the pavements and zebra crossings, baked at build time; pedestrians use `NavigationAgent3D` with RVO avoidance |
| Level of detail | **MeshOptimizer** (inside Godot's importer): automatic LODs and compressed meshes; the street is exported in 100 m chunks so far chunks use lower detail and off-screen ones are culled |
| Noise | **FastNoiseLite** (Godot's built-in FastNoise) drives the rain gusts |
| Models | **Blender** from code (`tools/`): the street, every texture (drawn in code, invented shop names), the taxi and kei van |
| Characters | the two rigged characters from the three.js game, animated from code (walk, run, idle, wave, cheer, dance, sit, drive) |
| Sound | made with **earshot**: city bed, rain, footsteps, horn, engine, crossing chirp, car door |
| Multiplayer | `server/server.js`: Express serves the web build, a WebSocket relays positions, chat and avatars |

Not used: **The-Forge** (native desktop/console only, it cannot run in a browser); **Ozz-Animation** (C++; Godot's own
skeleton animation does the same job). **Terrain3D** and **Effekseer** are planned for the island stage (both need the
GDExtension web build).

## Layout

    game/      Godot project (scripts/main.gd builds the world; player, car, traffic, npc, avatar, net, ui)
    server/    Node server + the exported web build in server/public
    tools/     Blender scripts: textures.py, build_tokyo.py, build_cars.py
    build.sh   rebuild (./build.sh --models to rebuild the Blender models too)

## Deploy (Render)

New *Web Service* from this repo: root directory `server`, build `npm install`, start `npm start`.
The web build in `server/public` is committed, so Render does not need Godot.
