# Pictures for the SmartScan tests

`astronaut.jpg` is the official NASA portrait of the astronaut Eileen Collins.

- Source: scikit-image 0.25.2, `skimage/data/astronaut.png`
  (https://github.com/scikit-image/scikit-image/blob/v0.25.2/skimage/data/astronaut.png,
  sha256 of the source file `88431cd9653ccd539741b555fb0a46b61558b301d4110412b5bc28b5e3ea6cb5`), which took it from the
  NASA Great Images database (https://flic.kr/p/r9qvLn).
- Licence, in the words of scikit-image (`skimage/data/_fetchers.py`): "No known copyright restrictions, released into the public domain."
- Change: we saved it as JPEG, in the same size of 512x512.

While it runs, `test_smartscan_detector.py` makes from this picture a group of people and a person who is cut by the edge.
There is no picture of a real class here.
