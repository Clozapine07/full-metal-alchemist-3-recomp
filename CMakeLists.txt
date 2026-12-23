# Project-local game target for Fullmetal Alchemist 3 (SLPM-66073).
# Composition only: ps2recomp/ itself is never modified. The generated C++
# translation units are attached to the upstream ps2EntryRunner target after
# ps2xRuntime/CMakeLists.txt has defined it.
cmake_minimum_required(VERSION 3.21)
project(FMA3Recomp LANGUAGES C CXX)

set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_EXPORT_COMPILE_COMMANDS ON)

# Only what the game executable needs. Recompiler/analyzer/studio/test stay off.
set(PS2X_BUILD_RECOMP   OFF CACHE BOOL "" FORCE)
set(PS2X_BUILD_ANALYZER OFF CACHE BOOL "" FORCE)
set(PS2X_BUILD_STUDIO   OFF CACHE BOOL "" FORCE)
set(PS2X_BUILD_TEST     OFF CACHE BOOL "" FORCE)

add_subdirectory("${CMAKE_CURRENT_SOURCE_DIR}/ps2recomp" ps2x_build)

set(FMA3_RECOMP_DIR "${CMAKE_CURRENT_SOURCE_DIR}/recomp_out" CACHE PATH "Directory holding generated game C++")
if(NOT EXISTS "${FMA3_RECOMP_DIR}/register_functions.cpp")
    message(FATAL_ERROR
        "recomp_out/register_functions.cpp missing - run ps2_recomp config/fma3.toml first")
endif()

file(GLOB FMA3_GENERATED_SOURCES CONFIGURE_DEPENDS "${FMA3_RECOMP_DIR}/*.cpp")
list(LENGTH FMA3_GENERATED_SOURCES FMA3_GENERATED_COUNT)
message(STATUS "FMA3: attaching ${FMA3_GENERATED_COUNT} generated translation units to ps2EntryRunner")

target_sources(ps2EntryRunner PRIVATE ${FMA3_GENERATED_SOURCES})
target_include_directories(ps2EntryRunner PRIVATE "${FMA3_RECOMP_DIR}")
