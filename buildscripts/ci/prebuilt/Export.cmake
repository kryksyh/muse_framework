# Loaded by CMAKE_PROJECT_audacity_INCLUDE for the CI package only.
function(collect_muse_targets directory)
    get_property(targets DIRECTORY "${directory}" PROPERTY BUILDSYSTEM_TARGETS)
    foreach(target IN LISTS targets)
        get_target_property(type ${target} TYPE)
        if(type MATCHES "LIBRARY$" OR target STREQUAL "museupdater")
            set_property(GLOBAL APPEND PROPERTY muse_exports ${target})
        endif()
    endforeach()
    get_property(children DIRECTORY "${directory}" PROPERTY SUBDIRECTORIES)
    foreach(child IN LISTS children)
        collect_muse_targets("${child}")
    endforeach()
endfunction()

function(export_muse)
    # The application supplies its own build number, revision and install paths.
    set_source_files_properties(
        "${MUSE_FRAMEWORK_SRC_PATH}/global/internal/baseapplication.cpp"
        "${MUSE_FRAMEWORK_SRC_PATH}/global/internal/globalconfiguration.cpp"
        TARGET_DIRECTORY muse_global PROPERTIES HEADER_FILE_ONLY ON
    )

    collect_muse_targets("${MUSE_FRAMEWORK_SRC_PATH}")
    get_property(targets GLOBAL PROPERTY muse_exports)
    # PCH files are compiler-local. Audacity also defines pugixml itself.
    list(REMOVE_ITEM targets muse_pch)
    export(TARGETS muse_pch pugixml FILE "${CMAKE_BINARY_DIR}/LocalTargets.cmake")
    export(TARGETS ${targets} FILE "${CMAKE_BINARY_DIR}/MuseTargets.cmake")

    file(WRITE "${CMAKE_BINARY_DIR}/MuseAliases.cmake" "")
    foreach(target IN LISTS targets)
        string(REGEX REPLACE "^muse_" "muse::" alias "${target}")
        if(alias MATCHES "^muse::" AND TARGET ${alias})
            file(APPEND "${CMAKE_BINARY_DIR}/MuseAliases.cmake" "add_library(${alias} ALIAS ${target})\n")
        endif()
    endforeach()
endfunction()

cmake_language(DEFER CALL export_muse)
