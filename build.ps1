# Build script for IOAD C++17 solver, verifier, and unit tests
# Compiles with g++ -std=c++17 -O2 without external dependencies.

$ErrorActionPreference = "Stop"

New-Item -ItemType Directory -Force -Path build | Out-Null

Write-Host "Compiling sa_ioad.exe..."
g++ -std=c++17 -O2 -Wall -Wextra src/sa_ioad.cpp -o build/sa_ioad.exe

Write-Host "Compiling verifier.exe..."
g++ -std=c++17 -O2 -Wall -Wextra src/verifier.cpp -o build/verifier.exe

Write-Host "Compiling test_components.exe..."
g++ -std=c++17 -O2 -Wall -Wextra tests/test_components.cpp -o build/test_components.exe

Write-Host "Running unit tests..."
.\build\test_components.exe

Write-Host "Build and unit tests succeeded!"
