#!/usr/bin/env python3
"""Instalação opcional (``pip install -e .``); para usar o programa basta ``pip install -r requirements.txt``."""
import os

from setuptools import find_packages, setup

HERE = os.path.abspath(os.path.dirname(__file__))

with open(os.path.join(HERE, "README.md"), encoding="utf-8") as f:
	long_description = f.read()
with open(os.path.join(HERE, "requirements.txt"), encoding="utf-8") as f:
	requirements = [l.strip() for l in f if l.strip() and not l.startswith("#")]

setup(
	name="puzzle-piece-finder",
	version="1.0.0",
	description="Computer vision system for solving jigsaw puzzles",
	long_description=long_description,
	long_description_content_type="text/markdown",
	url="https://github.com/tiagompita/puzzle-piece-finder",
	packages=find_packages(include=["src", "src.*"]),
	package_data={"src.interface": ["web/**/*"]},
	python_requires=">=3.12",
	install_requires=requirements,
	entry_points={"console_scripts": ["puzzle-mesa=src.interface.server:main"]},
)
