#ifndef UNICODE
#define UNICODE
#endif
#define _WIN32_WINNT 0x0600
#include <windows.h>
#include <stdio.h>
#include <wchar.h>

/* Grow mode retains 600 desktop objects to exceed Wine 9.22's first shared
 * session segment, then verifies a new GUI queue. Use an isolated prefix.
 * All desktops and windows are private, hidden, and closed normally. No
 * desktop is switched and no user input or existing window is changed. */
static DWORD WINAPI probe(void *unused)
{
    GUITHREADINFO info = {0};
    POINT cursor;
    BOOL ok;
    (void)unused;
    info.cbSize = sizeof(info);
    HWND window = CreateWindowExW(0, L"STATIC", L"", WS_POPUP, 0, 0, 1, 1,
                                   NULL, NULL, GetModuleHandleW(NULL), NULL);
    ok = window && CreateCaret(window, NULL, 1, 1) &&
         GetGUIThreadInfo(GetCurrentThreadId(), &info) && info.hwndCaret == window &&
         GetCursorPos(&cursor);
    DestroyCaret();
    if (window) DestroyWindow(window);
    return ok ? 0 : 1;
}

int wmain(int argc, WCHAR **argv)
{
    HDESK desktops[600];
    unsigned int count = 0, created = 0;
    DWORD status = 1;
    if (argc == 2 && !wcscmp(argv[1], L"--isolated-grow")) count = 600;
    else if (argc != 1) return 2;
    for (; created < count; ++created) {
        WCHAR name[80];
        swprintf(name, 80, L"SWSharedProbe-%lu-%u", GetCurrentProcessId(), created);
        desktops[created] = CreateDesktopW(name, NULL, NULL, 0,
                                           DESKTOP_READOBJECTS | DESKTOP_WRITEOBJECTS, NULL);
        if (!desktops[created]) break;
    }
    HANDLE thread = CreateThread(NULL, 0, probe, NULL, 0, NULL);
    if (thread) {
        if (WaitForSingleObject(thread, 30000) == WAIT_OBJECT_0)
            GetExitCodeThread(thread, &status);
        CloseHandle(thread);
    }
    for (unsigned int i = 0; i < created; ++i) CloseDesktop(desktops[i]);
    printf("{\"desktops\":%u,\"input_state_valid\":%s}\n", created, !status ? "true" : "false");
    return status || created != count ? 1 : 0;
}
