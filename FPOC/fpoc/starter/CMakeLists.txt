cmake_minimum_required(VERSION 3.22)
include(${SdkRootDirPath}/cmake/extension/mcux.cmake)
project(fpoc_demo LANGUAGES C CXX ASM
        PROJECT_BOARD_PORT_PATH ${board_root}/${board}/demo_apps/hello_world)
include(${SdkRootDirPath}/CMakeLists.txt)
mcux_add_source(BASE_PATH ${CMAKE_CURRENT_LIST_DIR} SOURCES main.c)
include(${SdkRootDirPath}/${board_root}/${board}/demo_apps/hello_world/reconfig.cmake OPTIONAL)
mcux_convert_binary(BINARY ${APPLICATION_BINARY_DIR}/${MCUX_SDK_PROJECT_NAME}.bin)
