cmake_minimum_required(VERSION 3.24)
project(stannum LANGUAGES C CXX)

include(${CMAKE_CURRENT_LIST_DIR}/cmake/Stannum.cmake)

if(PROJECT_IS_TOP_LEVEL)
  set(CMAKE_EXPORT_COMPILE_COMMANDS ON)   # clangd reads build/compile_commands.json
endif()

# ---- Customization -------------------------------------------------------
# Set these (as normal variables or -D) BEFORE add_subdirectory(stannum).
# Relative paths are resolved against the *consuming* project's root
# (CMAKE_SOURCE_DIR). Defaults point at the bundled example files.
set(STANNUM_RUST_DIR "${CMAKE_CURRENT_SOURCE_DIR}/rust"
    CACHE PATH "Rust crate dir (contains Cargo.toml, staticlib)")
set(STANNUM_SPEC "${CMAKE_CURRENT_SOURCE_DIR}/codegen_config.toml"
    CACHE FILEPATH "Binding spec (TOML)")
set(STANNUM_CPP_DIR "${CMAKE_CURRENT_SOURCE_DIR}/cpp/src"
    CACHE PATH "Dir whose *.cpp are your C++ implementations")
set(STANNUM_CPP_SOURCES ""
    CACHE STRING "Explicit C++ source list; if set, STANNUM_CPP_DIR is not globbed")
set(STANNUM_CPP_EXCLUDE "/main\\.cpp$"
    CACHE STRING "Regex of globbed files to leave out of the library")
set(STANNUM_INCLUDE_DIRS ""
    CACHE STRING "Extra PUBLIC include dirs (default: STANNUM_CPP_DIR)")
set(STANNUM_CRATE ""
    CACHE STRING "Cargo package name (default: read from Cargo.toml)")
set(STANNUM_CXX_STANDARD 20
    CACHE STRING "C++ standard required by the library's public headers")
option(STANNUM_BUILD_APP "Build a demo executable" OFF)
set(STANNUM_APP_MAIN "${CMAKE_CURRENT_SOURCE_DIR}/cpp/src/main.cpp"
    CACHE FILEPATH "main file for the demo executable")

foreach(_v STANNUM_RUST_DIR STANNUM_SPEC STANNUM_CPP_DIR STANNUM_APP_MAIN)
  if(${_v})
    cmake_path(ABSOLUTE_PATH ${_v} BASE_DIRECTORY ${CMAKE_SOURCE_DIR} NORMALIZE OUTPUT_VARIABLE _abs)
    set(${_v} "${_abs}")
  endif()
endforeach()

# ---- C++ sources ----------------------------------------------------------
if(STANNUM_CPP_SOURCES)
  set(_cpp_sources ${STANNUM_CPP_SOURCES})
else()
  file(GLOB _cpp_sources CONFIGURE_DEPENDS ${STANNUM_CPP_DIR}/*.cpp)
  if(STANNUM_CPP_EXCLUDE)
    list(FILTER _cpp_sources EXCLUDE REGEX "${STANNUM_CPP_EXCLUDE}")
  endif()
endif()

set(_include_dirs ${STANNUM_INCLUDE_DIRS})
if(NOT _include_dirs)
  set(_include_dirs ${STANNUM_CPP_DIR})
endif()

# Target `stannum` (alias stannum::stannum): C++ static lib that transitively
# links the Rust staticlib. generated.hpp + include dirs are PUBLIC.
stannum_add_bindings(stannum
  RUST_DIR ${STANNUM_RUST_DIR}
  SPEC     ${STANNUM_SPEC}
  SOURCES  ${_cpp_sources}
  INCLUDE_DIRS ${_include_dirs}
  CRATE    ${STANNUM_CRATE}
  CXX_STANDARD ${STANNUM_CXX_STANDARD})

if(STANNUM_BUILD_APP)
  add_executable(stannum_app ${STANNUM_APP_MAIN})
  target_link_libraries(stannum_app PRIVATE stannum::stannum)
endif()
