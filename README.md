# ascii-ocean

Big ASCII sea creatures drifting through your terminal, with marine snow and a passing school of fish.

Creatures: jellyfish, manta ray, sea turtle, humpback whale, lionfish.

## Run

```sh
python3 ocean.py
```

Python 3 standard library only, no dependencies. Needs a 24-bit colour terminal
(iTerm2, Ghostty, WezTerm, Kitty…); macOS Terminal.app shows the colours wrong.

## Keys

| Key | Action |
|---|---|
| `n` | next creature |
| `s` | style: `glyph` (dense glyphs), `lit` (colour blocks with bright glyphs), `dots` (braille) |
| `c` | creature colour: pink, teal, blue, violet, amber, coral, slate |
| `b` | background: paper, sand, black, night, ocean |
| `h` | hide / show the menu |
| `q` / `Esc` | quit |

## Test

```sh
python3 test_ocean.py
```

## Credits

The jellyfish, manta and sea turtle, and the rendering approach, are ported from
[ascii-animals](https://github.com/DesignerStephen1/ascii-animals) by drewdi and
[ascii-chrome-theme](https://github.com/Mukundkapoor26/ascii-chrome-theme) by Mukund Kapoor,
both MIT (see `LICENSE-ascii-animals`).
