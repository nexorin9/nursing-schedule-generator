"""Setup script for nursing-schedule-generator.

This setup.py is provided for backward compatibility.
For modern Python packaging, please use pyproject.toml instead.
"""

from setuptools import setup, find_packages

setup(
    name="nursing-schedule-generator",
    version="0.1.0",
    description="护理执行时间表生成器 - 基于约束求解器自动生成护理排班",
    author="Nursing Schedule Generator Team",
    packages=find_packages(),
    install_requires=[
        "or-tools>=9.4.0",
        "rich>=13.0.0",
        "pyyaml>=6.0",
        "click>=8.0.0",
    ],
    extras_require={
        "dev": [
            "pytest>=7.0.0",
            "pytest-cov>=4.0.0",
            "pytest-mock>=3.10.0",
            "pytest-timeout>=2.1.0",
        ],
        "test": [
            "pytest>=7.0.0",
            "pytest-cov>=4.0.0",
            "pytest-mock>=3.10.0",
            "pytest-timeout>=2.1.0",
        ],
    },
    entry_points={
        "console_scripts": [
            "nursing-schedule=cli.main:cli",
        ],
    },
    python_requires=">=3.10",
    classifiers=[
        "Development Status :: 4 - Beta",
        "Intended Audience :: Healthcare Industry",
        "License :: OSI Approved :: MIT License",
        "Programming Language :: Python :: 3",
        "Programming Language :: Python :: 3.10",
        "Programming Language :: Python :: 3.11",
        "Programming Language :: Python :: 3.12",
        "Topic :: Office/Business",
        "Topic :: Scientific/Engineering :: Artificial Intelligence",
    ],
)