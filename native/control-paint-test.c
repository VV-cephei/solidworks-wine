/* Regression probe for the opt-in Wine 9.22 PropertyManager repaint backport.
 * Follows the child HWND_TOPMOST behavior tested in Wine MR11543 (bug 27403).
 * Uses synthetic windows only, preferably on a private Xvfb display. */
#include <windows.h>
#include <stdio.h>

static HWND tracked;
static unsigned erases;
static LRESULT CALLBACK procedure(HWND window, UINT message, WPARAM w, LPARAM l)
{
    if (window == tracked && message == WM_ERASEBKGND) erases++;
    return DefWindowProcW(window, message, w, l);
}
static void pump(void)
{
    MSG message;
    for (unsigned i = 0; i < 20; i++) {
        while (PeekMessageW(&message, NULL, 0, 0, PM_REMOVE)) {
            TranslateMessage(&message);
            DispatchMessageW(&message);
        }
        Sleep(5);
    }
}
int main(void)
{
    WNDCLASSW cls = {0};
    cls.lpfnWndProc = procedure;
    cls.lpszClassName = L"SolidWorksWinePaintProbe";
    cls.hbrBackground = (HBRUSH)(COLOR_WINDOW + 1);
    if (!RegisterClassW(&cls)) return 2;
    HWND parent = CreateWindowW(cls.lpszClassName, L"Synthetic paint probe",
        WS_OVERLAPPEDWINDOW | WS_CLIPCHILDREN | WS_VISIBLE, 100, 100, 400, 400,
        NULL, NULL, NULL, NULL);
    HWND first = CreateWindowW(cls.lpszClassName, L"first", WS_CHILD | WS_VISIBLE,
        10, 10, 150, 150, parent, NULL, NULL, NULL);
    HWND second = CreateWindowW(cls.lpszClassName, L"second", WS_CHILD | WS_VISIBLE,
        80, 80, 150, 150, parent, NULL, NULL, NULL);
    if (!parent || !first || !second) return 2;
    UpdateWindow(parent);
    pump();
    RECT before, after;
    GetWindowRect(first, &before);
    RECT requested = before;
    MapWindowPoints(NULL, parent, (POINT *)&requested, 2);
    OffsetRect(&requested, 5, 5);
    tracked = parent;
    erases = 0;
    BOOL positioned = SetWindowPos(first, HWND_TOPMOST, requested.left, requested.top,
        requested.right - requested.left, requested.bottom - requested.top, 0);
    pump();
    GetWindowRect(first, &after);
    BOOL unchanged = EqualRect(&before, &after);
    printf("{\"positioned\":%s,\"rect_unchanged\":%s,\"parent_erases\":%u}\n",
        positioned ? "true" : "false", unchanged ? "true" : "false", erases);
    tracked = NULL;
    DestroyWindow(parent);
    UnregisterClassW(cls.lpszClassName, NULL);
    return positioned && unchanged && !erases ? 0 : 1;
}
