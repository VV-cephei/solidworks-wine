/* Run as SLDWORKS.exe ONLY in an isolated synthetic prefix/display. This
 * tests the production frame selector without vendor code or user documents. */
#define wmain window_tool_main
#include "window-tool.c"
#undef wmain

static void pump(void)
{
    MSG message;
    for (unsigned i = 0; i < 50; i++) {
        while (PeekMessageW(&message, NULL, 0, 0, PM_REMOVE)) {
            TranslateMessage(&message);
            DispatchMessageW(&message);
        }
        Sleep(10);
    }
}

static HWND window(const wchar_t *cls, DWORD style, HWND parent)
{
    return CreateWindowW(cls, L"Synthetic frame probe", style, 100, 100, 400, 300,
                         parent, NULL, GetModuleHandleW(NULL), NULL);
}

int wmain(void)
{
    const wchar_t *classes[] = {L"ProbeModelFrame", L"ProbeHelper", L"swMdiClient", L"swWelcomeScreen"};
    for (unsigned i = 0; i < 4; i++) {
        WNDCLASSW cls = {0};
        cls.lpfnWndProc = DefWindowProcW;
        cls.hInstance = GetModuleHandleW(NULL);
        cls.lpszClassName = classes[i];
        if (!RegisterClassW(&cls)) return 2;
    }
    HWND main = window(classes[0], WS_OVERLAPPEDWINDOW | WS_VISIBLE, NULL);
    if (!main || !window(classes[2], WS_CHILD | WS_VISIBLE, main)) return 2;
    HWND helpers[5];
    for (unsigned i = 0; i < 5; i++)
        if (!(helpers[i] = window(classes[1], WS_OVERLAPPEDWINDOW, NULL))) return 2;
    pump();
    struct existing_frame selected = {0};
    EnumWindows(find_existing_frame, (LPARAM)&selected);
    if (selected.count != 1 || selected.window != main) return 3;
    ShowWindow(main, SW_HIDE);
    if (show_existing()) return 4;
    pump();
    if (!IsWindowVisible(main)) return 5;
    ShowWindow(main, SW_MINIMIZE);
    if (show_existing()) return 6;
    pump();
    if (IsIconic(main)) return 7;
    for (unsigned i = 0; i < 5; i++) if (IsWindowVisible(helpers[i])) return 8;
    HWND second = window(classes[0], WS_OVERLAPPEDWINDOW, NULL);
    if (!second || !window(classes[2], WS_CHILD, second)) return 9;
    if (!show_existing() || IsWindowVisible(second)) return 10;
    DestroyWindow(second);
    HWND foreign = window(classes[3], WS_POPUP | WS_VISIBLE, helpers[0]);
    HWND dialog = window(L"#32770", WS_POPUP | WS_VISIBLE, main);
    HWND welcome = window(classes[3], WS_POPUP | WS_VISIBLE, main);
    HWND duplicate = window(classes[3], WS_POPUP | WS_VISIBLE, main);
    if (!foreign || !dialog || !welcome || !duplicate) return 11;
    if (dismiss_welcome(main) != 1 || !IsWindow(welcome) || !IsWindow(duplicate)) return 12;
    DestroyWindow(duplicate);
    if (dismiss_welcome(main) || IsWindowVisible(welcome)) return 13;
    if (!IsWindow(foreign) || !IsWindow(dialog) || !IsWindow(main)) return 14;
    if (dismiss_welcome(main) != 3) return 15;
    DestroyWindow(foreign);
    DestroyWindow(dialog);
    for (unsigned i = 0; i < 5; i++) DestroyWindow(helpers[i]);
    DestroyWindow(main);
    puts("{\"frame_selection\":true,\"hidden_restored\":true,\"minimized_restored\":true,"
         "\"helpers_untouched\":true,\"ambiguity_refused\":true,\"welcome_dismissed\":true,"
         "\"other_dialogs_untouched\":true,\"ambiguous_welcome_refused\":true}");
    return 0;
}
