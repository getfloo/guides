# Install a private npm dependency without putting its key in an image

With Docker BuildKit and Python 3, run `bash private-npm-build/check.sh` from the repo root. A temporary local registry inside the build accepts a fake token from a secret mount. The final package runs, and its image config and layer files contain no token. A first build downloads the base image; the build commands and runtime use no external network. The fixture image, token file and inspected export are removed. No real credential or private package is used.
