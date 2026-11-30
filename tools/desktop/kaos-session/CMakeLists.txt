cmake_minimum_required(VERSION 3.16)

project(kaos-session LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

find_package(Qt6 REQUIRED COMPONENTS Widgets DBus)
find_package(KF6Config REQUIRED)
find_package(KF6I18n REQUIRED)
find_package(KF6WindowSystem REQUIRED)
find_program(MSGFMT_EXECUTABLE msgfmt)

add_executable(kaos-session main.cpp)
target_link_libraries(
    kaos-session
    PRIVATE Qt6::Widgets Qt6::DBus KF6::ConfigCore KF6::I18n KF6::WindowSystem
)

install(TARGETS kaos-session RUNTIME DESTINATION bin)

# KI18n reads gettext catalogues from share/locale/<lang>/LC_MESSAGES.
if(MSGFMT_EXECUTABLE)
    file(GLOB PO_FILES "${CMAKE_CURRENT_SOURCE_DIR}/po/*.po")
    foreach(po_file IN LISTS PO_FILES)
        get_filename_component(language "${po_file}" NAME_WE)
        set(mo_file "${CMAKE_CURRENT_BINARY_DIR}/${language}/kaos-session.mo")
        add_custom_command(
            OUTPUT "${mo_file}"
            COMMAND "${CMAKE_COMMAND}" -E make_directory "${CMAKE_CURRENT_BINARY_DIR}/${language}"
            COMMAND "${MSGFMT_EXECUTABLE}" --check -o "${mo_file}" "${po_file}"
            DEPENDS "${po_file}"
            VERBATIM
        )
        add_custom_target("kaos-session-i18n-${language}" ALL DEPENDS "${mo_file}")
        install(FILES "${mo_file}"
                DESTINATION "share/locale/${language}/LC_MESSAGES")
    endforeach()
else()
    message(STATUS "msgfmt not found; building kaos-session without translated catalogues")
endif()
