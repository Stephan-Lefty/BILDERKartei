<div align="right">

[Deutsch](README.md) · **English** · [Changelog](CHANGELOG.md)

</div>

<img src="assets/icons/bilderkartei-128.png" align="left" width="96" alt="">

# BILDERKartei

**Tag your photos and find them again, without touching a single file.**

<br clear="left">

BILDERKartei looks at your photos, assigns keywords in German and English,
and sorts them into categories. You then find a picture by what is on it –
even when the file is called `DSC_4711.NEF`.

## A card index, not an album

The name is the architecture. A card index points at the archive instead of
containing it:

* **No image file is ever copied, moved or modified.** Not once.
* Keywords live in their own database, which is **backed up**.
* Your folder structure stays as it is. BILDERKartei does not tidy up.

Move a photo later and it is recognised again – by a fingerprint built from
file size and the start of the file, not by its path. The same shot in five
places is tagged **once**, and paid for once.

## What it does

| | |
|---|---|
| **Raw files** | Canon, Nikon, Sony, Fuji, Olympus, Panasonic, Pentax, Leica, Samsung, Sigma, Hasselblad, Phase One, Epson, Kodak, Minolta, Mamiya, Leaf, GoPro and DNG |
| **Detection** | The format is read from the file contents, not the extension. A `.jpg` that is really a PNG gets noticed |
| **Two languages** | Every keyword is created as a pair. Searching for "mountain" finds the same pictures as "berge" |
| **Free of charge** | Month, year, camera and "colour"/"black and white" come from the file itself – no request, no money |
| **Correct by hand** | Add and remove tags on a picture. What you remove stays removed, even after another run |
| **Built-in help** | Explains what costs money and what does not, what a batch is, and why a removed keyword does not come back |
| **Your editor** | Opens in darktable, GIMP, RawTherapee, digiKam and others – optionally a separate one for raw files |
| **Three systems** | Linux, Windows and macOS |

## Installing

```
pip install bilderkartei
```

Raw files additionally need **exiftool**. Without it BILDERKartei handles
only JPEG, PNG and comparable formats – and says so at startup.

Arch and Manjaro:

```
sudo pacman -S perl-image-exiftool
```

Debian and Ubuntu:

```
sudo apt install libimage-exiftool-perl
```

Tagging itself needs an API key for the image recognition, plus the
`anthropic` package:

```
pip install "bilderkartei[bilderkennung]"
```

Searching, browsing and opening work without it.

## What it costs

Tagging is the only place where BILDERKartei costs money, and **the amount
is shown before the run starts** – not afterwards on a bill.

Image size has the largest effect. BILDERKartei scales every picture down to
1024 pixels first; that is ample for the question of what is in the frame,
and costs a fraction of full resolution.

The configured model is **Haiku 4.5**, the cheapest one. Measured against a
real archive that is roughly **5.50 US dollars per thousand images**. For
finer descriptions, set a larger model in
`bilderkartei/verschlagwortung.py` – expect about five times the cost.

## Status

**Early version.** What is verified and what is not:

* **Scanning and preview extraction run against a real archive.** 809
  images, 407 of them Sony raw files, without a single failure – 170
  milliseconds per image on average. Raw files are in fact faster than
  JPEGs here, because the embedded preview is already small while a
  24-megapixel JPEG has to be decoded in full.
* **Tagging against the live API** is still outstanding. It is verified
  against a stand-in service – that is, against my own assumptions.
* **Windows and macOS** are untested. The code is written to be
  platform-independent; it has only ever run on Linux.

Open points are listed in [TODO.md](TODO.md) (German).

## Contributing

The tests run without extras:

```
python -m unittest discover -s tests
```

That includes checking every window for clipped text, at five font sizes:

```
QT_QPA_PLATFORM=offscreen python werkzeuge/lesbarkeit.py
```

The map of the source code is in [CLAUDE.md](CLAUDE.md) (German), including
the reasoning behind decisions that look odd from the outside.

## Licence

MIT. See [LICENSE](LICENSE).
