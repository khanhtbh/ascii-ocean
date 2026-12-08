# ascii-ocean

Big ASCII sea creatures drifting through your terminal, with marine snow and a passing school of fish.

Creatures: jellyfish, manta ray, sea turtle, humpback whale, lionfish.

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

Manta ray, `glyph` style:

```text
                                           oo%$%%XXtt:
                                      oXXX$%%%tostostt
                           .'.:   ooX$Xsssootoossttss;
                   .        ';;.t$XXtosotttos%X%ttstt   .
                             s$sostsoosss$@@@@@@X%oot             .
                       ::.` $Xsttoto$$@@@@@@XXXotott           '
                       .:.;oXtooosoots8Xsssttsssstot
                          t%sotooostotstttttosststt
                          %XssosXsostsssttstssstos:
                         ;$soss%@@@tsossooossssoto
                         X8ssooX@@8ostooooosoosos
                         XXtttoX@@$tstssostootoot
             '           X%otst$@@Xstootsotstoo;.:
                        `XXosos8@@$oosssoosot     :;:                .
                         8XstosoX8Xttttt;;          .;:   '    ;   '
                         %%stsssstoss;::             ':..
                         sXtosstott::                   :;:
   '      '    '          sttottt;                         :t.:
                          :.;.                               ;:     :    .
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
