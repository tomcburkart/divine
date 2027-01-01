# Third-party software on the Divine website

The static website (static mode, built by `scripts/build_static.py`) serves these
libraries unchanged, next to Divine's own code (MIT, `divine-LICENSE.txt`) and theme
content (CC BY-NC 4.0, `divine-LICENSE-CONTENT.txt`).

| Library | Version | License | Source |
| --- | --- | --- | --- |
| Pyodide (CPython compiled to WebAssembly, with the Python standard library) | 0.27.8 | MPL-2.0; CPython under the PSF License | https://github.com/pyodide/pyodide |
| jsQR (reads QR codes from the camera) | 1.4.0 | Apache-2.0 (`jsQR-LICENSE.txt`) | https://github.com/cozmo/jsQR |
| qrcode-generator (draws QR codes), © 2009 Kazuhiko Arase | 2.0.4 | MIT | https://github.com/kazuhikoarase/qrcode-generator |

Pyodide's source code, including its license texts, is available at the address above.
"QR Code" is a registered trademark of DENSO WAVE INCORPORATED.
