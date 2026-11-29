cmake_minimum_required(VERSION 3.16)

project(kaos-session LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

find_package(Qt6 REQUIRED COMPONENTS Widgets)
find_package(KF6Config REQUIRED)
find_package(KF6I18n REQUIRED)
find_package(KF6WindowSystem REQUIRED)

add_executable(kaos-session main.cpp)
target_link_libraries(
    kaos-session
    PRIVATE Qt6::Widgets KF6::ConfigCore KF6::I18n KF6::WindowSystem
)

install(TARGETS kaos-session RUNTIME DESTINATION bin)
