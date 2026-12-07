"""Astral Age Sprint entrypoint (make.fun program/v1).

The judge reads one image: keyframes.jpg, the sheet of 8 stills taken from
video.mp4 (see RULES.txt for the exact ffmpeg commands that made it).
This program copies that sheet to /output/entry.png and prints its path.

Standard library only.
"""
import os
import shutil

HERE = os.path.dirname(os.path.abspath(__file__))
OUT_DIR = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")


def main():
    sheet = os.path.join(HERE, "keyframes.jpg")
    out = os.path.join(OUT_DIR, "entry.png")
    os.makedirs(OUT_DIR, exist_ok=True)
    shutil.copyfile(sheet, out)
    print(out)


if __name__ == "__main__":
    main()
