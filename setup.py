"""Share the exact same inverse kinematics across companion and headset."""

from setuptools import Extension, setup

setup(
    ext_modules=[
        Extension(
            "pico_robot._kinematics",
            sources=["host/native/kinematics.cpp"],
            include_dirs=["core/include"],
            language="c++",
            extra_compile_args=["-std=c++17", "-O3"],
        )
    ]
)
