from setuptools import find_packages, setup


setup(
    name="quant-lab",
    version="0.1.0",
    description="Extensible A-share and crypto backtesting platform",
    packages=find_packages(include=["quant_lab", "quant_lab.*"]),
    include_package_data=True,
    install_requires=[
        "pandas>=2.1",
        "numpy>=1.26",
        "pydantic>=2.6",
        "pydantic-settings>=2.2",
        "typer>=0.12",
        "fastapi>=0.110",
        "uvicorn>=0.29",
        "httpx>=0.27",
        "sqlalchemy>=2.0",
        "alembic>=1.13",
        "adata>=2.8.2",
        "pyarrow>=15.0",
    ],
    extras_require={
        "dev": ["pytest>=8.1", "pytest-cov>=5.0"],
    },
    python_requires=">=3.9",
)
