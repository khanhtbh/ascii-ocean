# ascii-ocean

Big ASCII sea creatures drifting through your terminal, with marine snow and a passing school of fish.

Each creature is shown from the angle you'd usually see it at in the water:

| Creature | View |
|---|---|
| jellyfish | side-on, bell up, tentacles trailing |
| manta ray | from below, as it glides over you: pale belly with its own spot pattern, gill slits, mouth between unrolled head fins |
| sea turtle | from above, the way snorkelers see one: shell, rowing front flippers |
| humpback whale | side-on as it passes: dark back, pale grooved throat, long white flipper, flukes that tilt as they beat |
| lionfish | side-on, hovering over the reef: crown of spines, banded body, fan-shaped side fins |

Side-on creatures face left or right and tilt their nose up or down a little. To change direction they
turn around, getting shorter on screen as they face toward or away from you.

Jellyfish, `glyph` style (one frame, colour stripped):

```text
              `           ''.;;::..;:.;.;:;;.::;:'
                         .:::..::.;;..:;:;;:;.::;:'
 '                      :;.:;;;;...o%s%Xtt;;:.;:::.::
                       '.;;;..;.%8@@8@$8@@@8s.:.;.;.;'
                      ::...:;.o@@8$$$88$8%@@@$o::.;.;::
                      ::.;..:%@88$%8$$8%8X8$%$88;.;....'
                     '::;::;t@@$XX8%X$$sX$$XXXX8@;;;:;...
                     ....:;:$8XsXsss$ssX%s%X%$sos@;:..:;:
           `         ';;;:::@$s%%Xsooosts;tst;tto8$:::::::
              '      ::...:%@otto;os;to;;;to;tss%%@s:::;..
                     '.;:.::@ssto;ot:;;s%o%s$%$t%t8s;:..;:
                     '.;.;.:@@%%%X%XXsssst;t:;:t:::.
                      :.;:;;s8%8ost;t;;tttooto;t               '
                      :;;.;:'s...; t ttt.t;t;;;;.
                       .          t.;tot. o';;s.:        '
                                  ;;s;:ot:;o:o:ot
                          '        o:;;.; :; :;tt
                                    ot;;to t tt:;.                           '
                '                   ;; oot tt::;tt              `
                                     ; .tt;t.;.tt.: '     `
                       '          . .:;:tto:;..':.t;;
                                     .ottt;t;t::;;:t:                   `
                                    .`;.:t::. .;:;  ;:.
       `                              .;.;t'::'::  :.;:''     .
                                       ;:;.:;;::     :' '.'                 `
                                       . : ;..:;':  ' ;   ':
                                      .  ::`t;:::'.   .    .'
```

Manta ray from below, `glyph` style:

```text
                                 `:.
                                so;t:
                              s$$$%$o:
                            ;s%%%X%XXo:
                           s$XX$%$$XX%o
                         t%%$%X$%$%X$X%t
                        ;$$$%X$$%%XX%%$t.
                  .'.:.'sXosX%oXosXXX%Xst
                     ::.%sss%ss%sXs%XssX%.
                      ;:Xss%s%o%XssX%s%XXt::;
                  '..'.:sXooos%osXXssoX%st  :.:.:;::.;;;;.
                   ::':.$%sooXooX%sX$%$st
                        s$XX$$XX$%%$$X%t
                         %%%$%X%%%%$$%s.
                          tX$$XX%XX$X%:
                           t$$%%$%$$%:
                             s%XXX$s;
                              ;ottt;
                               '.;'
                                 `
```

Humpback whale side-on, `glyph` style:

```text
                                             oso;
                           ot:;;.'.s;:t%tt;to;:;sstt;;osoootXt%%%ostt
                           XXo:::toXssott:;;tt:;;ot.;;;.;;....%tt;...o:.
                                    ts$%88$XX%X%%ots%%o%%%X%X%stt;ss%%%t
                                         oos$8$$@$@X$8@@@@8@@%%%X%XXXXo
                                               tt%s88@@@@8X%%XX%%o
                                              :X$8@@X$s
                                              ;;s
```

In the terminal these are 24-bit colour and animated at 60 fps.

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
