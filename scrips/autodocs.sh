#!/bin/bash
rm -f app/docs/build/html/*.html

cd docs || exit 1
make html
