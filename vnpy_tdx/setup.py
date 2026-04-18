from setuptools import setup, find_packages

with open("README.md", "r", encoding="utf-8") as f:
    long_description = f.read()

setup(
    name="vnpy_tdx",
    version="1.0.0",
    description="TDX datafeed for vn.py",
    long_description=long_description,
    long_description_content_type="text/markdown",
    author="Your Name",
    author_email="your.email@example.com",
    url="https://github.com/zmofyyy/vnpy",
    packages=find_packages(),
    python_requires=">=3.10",
    install_requires=[
        "pytdx>=1.72",
        "vnpy>=3.0.0",
    ],
    classifiers=[
        "Development Status :: 3 - Alpha",
        "License :: OSI Approved :: MIT License",
        "Operating System :: Microsoft :: Windows",
        "Operating System :: POSIX :: Linux",
        "Operating System :: MacOS",
        "Programming Language :: Python :: 3",
        "Programming Language :: Python :: 3.10",
        "Programming Language :: Python :: 3.11",
        "Programming Language :: Python :: 3.12",
        "Programming Language :: Python :: 3.13",
        "Topic :: Office/Business :: Financial :: Investment",
        "Natural Language :: Chinese (Simplified)",
    ],
    keywords="quant trading vnpy tdx datafeed",
)