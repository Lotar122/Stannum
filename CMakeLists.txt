cmake_minimum_required(VERSION 3.24)
project(rustycpp LANGUAGES C CXX)

include(${CMAKE_CURRENT_LIST_DIR}/cmake/Rustycpp.cmake)

if(PROJECT_IS_TOP_LEVEL)
  set(CMAKE_EXPORT_COMPILE_COMMANDS ON)   # clangd reads build/compile_commands.json
endif()

# ---- Customization -------------------------------------------------------
# Set these (as normal variables or -D) BEFORE add_subdirectory(rustycpp).
# Relative paths are resolved against the *consuming* project's root
# (CMAKE_SOURCE_DIR). Defaults point at the bundled example files.
set(RUSTYCPP_RUST_DIR "${CMAKE_CURRENT_SOURCE_DIR}/rust"
    CACHE PATH "Rust crate dir (contains Cargo.toml, staticlib)")
set(RUSTYCPP_SPEC "${CMAKE_CURRENT_SOURCE_DIR}/codegen_config.toml"
    CACHE FILEPATH "Binding spec (TOML)")
set(RUSTYCPP_CPP_DIR "${CMAKE_CURRENT_SOURCE_DIR}/cpp/src"
    CACHE PATH "Dir whose *.cpp are your C++ implementations")
set(RUSTYCPP_CPP_SOURCES ""
    CACHE STRING "Explicit C++ source list; if set, RUSTYCPP_CPP_DIR is not globbed")
set(RUSTYCPP_CPP_EXCLUDE "/main\\.cpp$"
    CACHE STRING "Regex of globbed files to leave out of the library")
set(RUSTYCPP_INCLUDE_DIRS ""
    CACHE STRING "Extra PUBLIC include dirs (default: RUSTYCPP_CPP_DIR)")
set(RUSTYCPP_CRATE ""
    CACHE STRING "Cargo package name (default: read from Cargo.toml)")
set(RUSTYCPP_CXX_STANDARD 20
    CACHE STRING "C++ standard required by the library's public headers")
option(RUSTYCPP_BUILD_APP "Build a demo executable" OFF)
set(RUSTYCPP_APP_MAIN "${CMAKE_CURRENT_SOURCE_DIR}/cpp/src/main.cpp"
    CACHE FILEPATH "main file for the demo executable")

foreach(_v RUSTYCPP_RUST_DIR RUSTYCPP_SPEC RUSTYCPP_CPP_DIR RUSTYCPP_APP_MAIN)
  if(${_v})
    cmake_path(ABSOLUTE_PATH ${_v} BASE_DIRECTORY ${CMAKE_SOURCE_DIR} NORMALIZE OUTPUT_VARIABLE _abs)
    set(${_v} "${_abs}")
  endif()
endforeach()

# ---- C++ sources ----------------------------------------------------------
if(RUSTYCPP_CPP_SOURCES)
  set(_cpp_sources ${RUSTYCPP_CPP_SOURCES})
else()
  file(GLOB _cpp_sources CONFIGURE_DEPENDS ${RUSTYCPP_CPP_DIR}/*.cpp)
  if(RUSTYCPP_CPP_EXCLUDE)
    list(FILTER _cpp_sources EXCLUDE REGEX "${RUSTYCPP_CPP_EXCLUDE}")
  endif()
endif()

set(_include_dirs ${RUSTYCPP_INCLUDE_DIRS})
if(NOT _include_dirs)
  set(_include_dirs ${RUSTYCPP_CPP_DIR})
endif()

# Target `rustycpp` (alias rustycpp::rustycpp): C++ static lib that transitively
# links the Rust staticlib. generated.hpp + include dirs are PUBLIC.
rustycpp_add_bindings(rustycpp
  RUST_DIR ${RUSTYCPP_RUST_DIR}
  SPEC     ${RUSTYCPP_SPEC}
  SOURCES  ${_cpp_sources}
  INCLUDE_DIRS ${_include_dirs}
  CRATE    ${RUSTYCPP_CRATE}
  CXX_STANDARD ${RUSTYCPP_CXX_STANDARD})

if(RUSTYCPP_BUILD_APP)
  add_executable(rustycpp_app ${RUSTYCPP_APP_MAIN})
  target_link_libraries(rustycpp_app PRIVATE rustycpp::rustycpp)
endif()
