sci-fi-sounds/laserLarge_000.ogg ("Laser large 1 (medium length, medium)", title by Patch) by Kenney (Kenney, https://kenney.nl/assets/sci-fi-sounds), licensed CC0 1.0 Universal (https://creativecommons.org/publicdomain/zero/1.0/). Changed by Patch: credit added to the Ogg comments (not re-encoded).

Shield Attack used this clip for `beam-pulse.wav`. The synthesized `beam.wav` uses the original laser's falling pitch as a short pulse that fades before the next damage tick.

## Included sounds

| Game file | Credit |
| --- | --- |
| `enemy_hit.wav` | [bones.mp3](https://freesound.org/people/Kneeling/sounds/473526/) by Kneeling, CC0 1.0. Cut to 1.70–2.60 s. |
| `boss_fall.wav` | [Body - Fall, heavy dangerous](https://freesound.org/people/Vrymaa/sounds/734629/) by Vrymaa, CC0 1.0. Cut to the first impact. |
| `hero_roar.wav` | [Male Yelling out a War Cry 4 (without reverb)](https://freesound.org/people/WelvynZPorterSamples/sounds/621335/) by WelvynZPorterSamples, CC0 1.0. Cut to 0.74–3.74 s, amplified and faded. |

## Included music

| Game file | Credit |
| --- | --- |
| `boss_music.wav` | [Epic Boss Battle (Seamlessly Looping)](https://opengameart.org/content/boss-battle-music) by Juhani Junkala (SubspaceAudio), [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/). |

## Original synthesized effects

The following 18 WAV files are generated with oscillators, noise and resonant filters in `tools/build_game_sfx.py`. The design uses the selected effects' descriptions as references. The generated WAVs contain no recordings from Uppbeat.

The audition order is `sword`, `guard`, `parry`, `player_hit`, `boss_hit`, `beam`, `ranged_cast`, `boss_spawn`, `boss_charge`, `boss_recoil`, `boss_recoil_armour`, `boss_swing`, `boss_slam`, `boss_rocks`, `button`, `gate`, `footstep`, and `defeat`.

To rebuild and make a single audition file, run `python -m tools.build_game_sfx --preview .scratch/shield-attack-sfx-preview.wav`.

## Selected Uppbeat tracks and reference effects

The menu, wave and victory MP3 files are local downloads. To import licensed downloads, name them by the stems below in a separate source directory and run `python -m tools.prepare_audio <source-directory>`. Importing an effect replaces its generated WAV. The tool mixes `charge_run` and `charge_stomp` into `boss_charge.wav`. Check [Uppbeat licensing](https://uppbeat.io/uppbeat-basic-license) for coverage of the Windows game before distributing any Uppbeat files.

| Source filename stem | Selected audio |
| --- | --- |
| `menu_music` | [Dusklight — all:ambient](https://uppbeat.io/music/tracks/all-ambient/dusklight) |
| `wave_music` | [Relentless — Iros Young](https://uppbeat.io/music/tracks/iros-young/relentless) |
| `victory_music` | [Halls Of Ancients — Ian Aisling](https://uppbeat.io/music/tracks/ian-aisling/halls-of-ancients) |
| `sword` | [Sword Woosh](https://uppbeat.io/sfx/sword-woosh/7002/22897) |
| `guard` | [Dagger Shield Slash](https://uppbeat.io/sfx/dagger-shield-slash/9449/25292) |
| `parry` | [Sword Clash – Heavy](https://uppbeat.io/sfx/sword-clash-heavy/168364/61860), shared across all enemy types |
| `player_hit` | [Combat – Punch & Male Grunt](https://uppbeat.io/sfx/combat-punch-male-grunt/167237/58901) |
| `boss_hit` | [Heavy Thud Impact](https://uppbeat.io/sfx/heavy-thud-impact/829/1450) |
| `beam` | [Laser Eyes Energy Beam](https://uppbeat.io/sfx/laser-eyes-energy-beam/11833/30605), trimmed and faded for one beam pulse |
| `ranged_cast` | [Magic Spell – Sparkle Blast](https://uppbeat.io/sfx/magic-spell-sparkle-blast/8696/22666) |
| `boss_spawn` | [Troll Monster – Battle Roar](https://uppbeat.io/sfx/troll-monster-battle-roar/5311/8801) |
| `charge_run` | [Footsteps Running on Stone](https://uppbeat.io/sfx/footsteps-running-on-stone/4179/17746) |
| `charge_stomp` | [Giant Monster Footstep](https://uppbeat.io/sfx/giant-monster-footstep/162323/40858), mixed as four impacts |
| `boss_recoil` | [Boom & Rumble](https://uppbeat.io/sfx/boom-rumble/12402/31008), shortened |
| `boss_recoil_armour` | [Metal Armour Movement (Medium)](https://uppbeat.io/sfx/metal-armour-movement-medium/7691/23579), shortened |
| `boss_swing` | [Swoosh – Hard Whoosh](https://uppbeat.io/sfx/swoosh-hard-whoosh/4804/6794) |
| `boss_slam` | [Rock Impact (Large)](https://uppbeat.io/sfx/rock-impact-large/819/1438) |
| `boss_rocks` | [Earthquake – Small Shake & Falling Debris](https://uppbeat.io/sfx/earthquake-small-shake-falling-debris/15788/32965) |
| `button` | [UI – Soft Click](https://uppbeat.io/sfx/ui-soft-click/184339/86586) |
| `gate` | [Chain Dragged Slowly](https://uppbeat.io/sfx/chain-dragged-slowly/166444/58111) |
| `footstep` | [Footsteps Walking on Large Stones](https://uppbeat.io/sfx/footsteps-walking-on-large-stones-snow-boots/168801/54229) |
| `defeat` | [Game Over – Fantasy Game Impact](https://uppbeat.io/sfx/game-over-fantasy-game-impact/167871/59097) |
