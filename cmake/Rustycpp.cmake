include_guard(GLOBAL)

# Directory that holds codegen/ (resolved at include time, not call time).
set(_RUSTYCPP_ROOT "${CMAKE_CURRENT_LIST_DIR}/.." CACHE INTERNAL "rustycpp root")
cmake_path(NORMAL_PATH _RUSTYCPP_ROOT)

if(NOT COMMAND corrosion_import_crate)
  include(FetchContent)
  FetchContent_Declare(Corrosion
    GIT_REPOSITORY https://github.com/corrosion-rs/corrosion.git
    GIT_TAG v0.5)
  FetchContent_MakeAvailable(Corrosion)
endif()

# rustycpp_add_bindings(<name>
#     RUST_DIR <dir with Cargo.toml>         # staticlib crate; must include!(env!("CODEGEN_RS"))
#     SPEC <codegen_config.toml>
#     [SOURCES <cpp files...>]                # your C++ implementations (e.g. greet_impl)
#     [INCLUDE_DIRS <dirs...>]                # extra PUBLIC include dirs
#     [CRATE <cargo package name>]            # default: read from Cargo.toml
#     [CXX_STANDARD <n>])                     # default 17
#
# Creates static library <name> (alias rustycpp::<name>). Link it and
# #include "generated.hpp". The Rust crate is linked in transitively.
function(rustycpp_add_bindings name)
  # Per-call: variables set in an included/subdirectory scope aren't visible to the caller.
  find_package(Python3 REQUIRED COMPONENTS Interpreter)
  cmake_parse_arguments(ARG "" "RUST_DIR;SPEC;CRATE;CXX_STANDARD" "SOURCES;INCLUDE_DIRS" ${ARGN})
  if(NOT ARG_RUST_DIR OR NOT ARG_SPEC)
    message(FATAL_ERROR "rustycpp_add_bindings: RUST_DIR and SPEC are required")
  endif()
  cmake_path(ABSOLUTE_PATH ARG_RUST_DIR BASE_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR} NORMALIZE)
  cmake_path(ABSOLUTE_PATH ARG_SPEC     BASE_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR} NORMALIZE)
  if(NOT ARG_CXX_STANDARD)
    set(ARG_CXX_STANDARD 17)
  endif()

  if(NOT ARG_CRATE)
    file(STRINGS ${ARG_RUST_DIR}/Cargo.toml _name_line REGEX "^[ \t]*name[ \t]*=" LIMIT_COUNT 1)
    string(REGEX REPLACE "^[^\"]*\"([^\"]+)\".*$" "\\1" ARG_CRATE "${_name_line}")
    if(NOT ARG_CRATE)
      message(FATAL_ERROR "rustycpp_add_bindings: cannot read package name; pass CRATE")
    endif()
  endif()

  # ---- Codegen: TOML spec -> generated.rs / generated.hpp / generated.cpp ----
  set(codegen_src ${_RUSTYCPP_ROOT}/codegen)
  file(GLOB codegen_py ${codegen_src}/*.py)
  file(GLOB codegen_templates ${codegen_src}/templates/*)
  set(out_dir ${CMAKE_CURRENT_BINARY_DIR}/${name}_generated)
  set(rs_out  ${out_dir}/generated.rs)
  set(hpp_out ${out_dir}/generated.hpp)
  set(cpp_out ${out_dir}/generated.cpp)
  set(cmd ${Python3_EXECUTABLE} ${codegen_src}/generate.py --spec ${ARG_SPEC} --out-dir ${out_dir})

  # Generate at configure time so headers exist for clangd immediately...
  set_property(DIRECTORY APPEND PROPERTY CMAKE_CONFIGURE_DEPENDS
               ${ARG_SPEC} ${codegen_py} ${codegen_templates})
  execute_process(COMMAND ${cmd} RESULT_VARIABLE rc)
  if(NOT rc EQUAL 0)
    message(FATAL_ERROR "Code generation failed for '${name}'")
  endif()

  # ...and regenerate on build when the spec or generator changes.
  add_custom_command(
    OUTPUT  ${rs_out} ${hpp_out} ${cpp_out}
    COMMAND ${cmd}
    DEPENDS ${codegen_py} ${codegen_templates} ${ARG_SPEC}
    COMMENT "Generating Rust and C++ bindings for ${name}"
    VERBATIM)
  add_custom_target(${name}_gencode DEPENDS ${rs_out} ${hpp_out} ${cpp_out})

  # ---- Rust staticlib (target name = Cargo package name) ----
  # If the crate was already imported by the caller (e.g. wasmrust), reuse it.
  if(NOT TARGET ${ARG_CRATE})
    corrosion_import_crate(MANIFEST_PATH ${ARG_RUST_DIR}/Cargo.toml)
  endif()
  corrosion_set_env_vars(${ARG_CRATE} CODEGEN_RS=${rs_out})
  add_dependencies(cargo-prebuild_${ARG_CRATE} ${name}_gencode)  # cargo needs generated.rs first

  # ---- C++ side ----
  set_source_files_properties(${cpp_out} PROPERTIES GENERATED TRUE)
  add_library(${name} STATIC ${ARG_SOURCES} ${cpp_out})
  add_library(rustycpp::${name} ALIAS ${name})
  target_include_directories(${name} PUBLIC ${out_dir} ${ARG_INCLUDE_DIRS})
  target_compile_features(${name} PUBLIC cxx_std_${ARG_CXX_STANDARD})
  add_dependencies(${name} ${name}_gencode)

  # Rust calls C++-implemented functions, C++ calls Rust ones: static libs
  # form a cycle; CMake repeats them on the link line.
  target_link_libraries(${name} PUBLIC ${ARG_CRATE})
  target_link_libraries(${ARG_CRATE} INTERFACE ${name})
endfunction()
