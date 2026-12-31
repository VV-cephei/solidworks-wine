#ifndef UNICODE
#define UNICODE
#endif
#ifndef _WIN32_WINNT
#define _WIN32_WINNT 0x0600
#endif
#include <windows.h>
#include <stdio.h>
#include <wchar.h>
#include <stdlib.h>

/* Capture only the explicitly selected application's visible frame. No input,
 * activation, PrintWindow (which can hang), or document changes are sent. */
static int capture(HWND window, DWORD expected_pid, const wchar_t *path)
{
    DWORD pid = 0, written;
    RECT rect;
    HDC source = NULL, memory = NULL;
    HBITMAP bitmap = NULL;
    HGDIOBJ previous = NULL;
    HANDLE file = INVALID_HANDLE_VALUE;
    void *pixels = NULL;
    BITMAPINFO info = {0};
    BITMAPFILEHEADER header = {0};
    int result = 1;
    GetWindowThreadProcessId(window, &pid);
    if (!IsWindow(window) || !expected_pid || pid != expected_pid ||
        !IsWindowVisible(window) || IsIconic(window) ||
        !GetWindowRect(window, &rect) ||
        !MonitorFromRect(&rect, MONITOR_DEFAULTTONULL)) {
        fputs("Capture requires a visible, restored window owned by the selected process\n", stderr);
        return 1;
    }
    int width = rect.right - rect.left, height = rect.bottom - rect.top;
    if (width <= 0 || height <= 0 || width > 8192 || height > 8192) return 1;
    info.bmiHeader.biSize = sizeof(BITMAPINFOHEADER);
    info.bmiHeader.biWidth = width;
    info.bmiHeader.biHeight = -height;
    info.bmiHeader.biPlanes = 1;
    info.bmiHeader.biBitCount = 32;
    info.bmiHeader.biCompression = BI_RGB;
    info.bmiHeader.biSizeImage = (DWORD)width * height * 4;
    source = GetWindowDC(window);
    if (!source) goto done;
    memory = CreateCompatibleDC(source);
    if (!memory) goto done;
    bitmap = CreateDIBSection(source, &info, DIB_RGB_COLORS, &pixels, NULL, 0);
    if (!bitmap) goto done;
    previous = SelectObject(memory, bitmap);
    if (!previous || previous == HGDI_ERROR) goto done;
    if (!BitBlt(memory, 0, 0, width, height, source, 0, 0, SRCCOPY)) goto done;
    GdiFlush();
    header.bfType = 0x4d42;
    header.bfOffBits = sizeof(header) + sizeof(BITMAPINFOHEADER);
    header.bfSize = header.bfOffBits + info.bmiHeader.biSizeImage;
    file = CreateFileW(path, GENERIC_WRITE, 0, NULL, CREATE_NEW, FILE_ATTRIBUTE_NORMAL, NULL);
    if (file == INVALID_HANDLE_VALUE) goto done;
    if (!WriteFile(file, &header, sizeof(header), &written, NULL) || written != sizeof(header) ||
        !WriteFile(file, &info.bmiHeader, sizeof(BITMAPINFOHEADER), &written, NULL) ||
        written != sizeof(BITMAPINFOHEADER) ||
        !WriteFile(file, pixels, info.bmiHeader.biSizeImage, &written, NULL) ||
        written != info.bmiHeader.biSizeImage) goto done;
    printf("{\"width\":%d,\"height\":%d,\"process_id\":%lu,"
           "\"rect\":[%ld,%ld,%ld,%ld]}\n", width, height, pid,
           rect.left, rect.top, rect.right, rect.bottom);
    result = 0;
done:
    if (file != INVALID_HANDLE_VALUE) {
        CloseHandle(file);
        if (result) DeleteFileW(path);
    }
    if (previous && previous != HGDI_ERROR) SelectObject(memory, previous);
    if (bitmap) DeleteObject(bitmap);
    if (memory) DeleteDC(memory);
    if (source) ReleaseDC(window, source);
    if (result) fputs("Window capture failed (or output already exists)\n", stderr);
    return result;
}

static BOOL CALLBACK child(HWND window, LPARAM unused)
{
    wchar_t title[2048], cls[128];
    (void)unused;
    GetClassNameW(window, cls, 128);
    if (!wcsicmp(cls, L"Edit")) wcscpy(title, L"[input redacted]");
    else GetWindowTextW(window, title, 2048);
    if (IsWindowVisible(window))
        wprintf(L"  %p id=%d %ls %ls\n", window, GetDlgCtrlID(window), cls, title);
    return TRUE;
}

static BOOL CALLBACK top(HWND window, LPARAM pid)
{
    DWORD owner;
    wchar_t title[2048];
    GetWindowThreadProcessId(window, &owner);
    if ((pid && owner != (DWORD)pid) || !IsWindowVisible(window)) return TRUE;
    GetWindowTextW(window, title, 2048);
    wprintf(L"%p pid=%lu %ls\n", window, owner, title);
    EnumChildWindows(window, child, 0);
    return TRUE;
}

/* Layout diagnostics deliberately omit all captions and input contents. */
struct layout_context { DWORD pid; unsigned int count; };

/* Exact SOLIDWORKS 2026 layout signature: an oversized non-MDI app pane in
 * front of model children. Ordinary narrow task panes must remain untouched. */
static unsigned int obscuring_panes(HWND frame)
{
    unsigned int count = 0;
    for (HWND client = GetWindow(frame, GW_CHILD); client; client = GetWindow(client, GW_HWNDNEXT)) {
        wchar_t cls[128] = L"";
        RECT outer;
        GetClassNameW(client, cls, 128);
        if (wcscmp(cls, L"swMdiClient") || !GetWindowRect(client, &outer)) continue;
        LONG width = outer.right - outer.left, height = outer.bottom - outer.top;
        if (width <= 0 || height <= 0) continue;
        for (HWND pane = GetWindow(client, GW_CHILD); pane; pane = GetWindow(pane, GW_HWNDNEXT)) {
            RECT rect;
            GetClassNameW(pane, cls, 128);
            if (wcscmp(cls, L"AfxWnd140u") || !IsWindowVisible(pane) ||
                (GetWindowLongW(pane, GWL_EXSTYLE) & WS_EX_MDICHILD) || !GetWindowRect(pane, &rect))
                continue;
            RECT overlap;
            if (IntersectRect(&overlap, &outer, &rect) &&
                (LONGLONG)(overlap.right - overlap.left) * 5 >= (LONGLONG)width * 4 &&
                (LONGLONG)(overlap.bottom - overlap.top) * 5 >= (LONGLONG)height * 4)
                count++;
        }
    }
    return count;
}

static int prepare_workspace(HWND frame, DWORD wanted)
{
    DWORD owner = 0;
    GetWindowThreadProcessId(frame, &owner);
    if (!wanted || owner != wanted || GetAncestor(frame, GA_ROOT) != frame ||
        !IsWindowVisible(frame) || IsIconic(frame)) return 1;
    unsigned int before = obscuring_panes(frame);
    if (before > 1) { fputs("Ambiguous app-pane layout\n", stderr); return 1; }
    if (before) {
        DWORD_PTR result;
        /* ID verified from the installed 34.3.2 English menu resources. */
        if (!SendMessageTimeoutW(frame, WM_COMMAND, MAKEWPARAM(38197, 0), 0,
                                 SMTO_ABORTIFHUNG, 2000, &result)) return 1;
        for (unsigned int i = 0; i < 20 && obscuring_panes(frame); i++) Sleep(25);
    }
    unsigned int after = obscuring_panes(frame);
    printf("{\"changed\":%s,\"obscuring_panes_before\":%u,\"obscuring_panes_after\":%u}\n",
           before ? "true" : "false", before, after);
    return after ? 1 : 0;
}

static BOOL CALLBACK layout_window(HWND window, LPARAM data)
{
    struct layout_context *context = (struct layout_context *)data;
    DWORD pid = 0;
    RECT rect = {0};
    wchar_t cls[128] = L"";
    GetWindowThreadProcessId(window, &pid);
    if (pid != context->pid) return TRUE;
    if (context->count >= 2048) return FALSE;
    context->count++;
    GetWindowRect(window, &rect);
    GetClassNameW(window, cls, 128);
    wprintf(L"%p\t%p\t%d\t%ld\t%ld\t%ld\t%ld\t%d\t%08lx\t%08lx\t%ls\n",
            window, GetParent(window), GetDlgCtrlID(window), rect.left, rect.top,
            rect.right - rect.left, rect.bottom - rect.top, IsWindowVisible(window),
            (unsigned long)GetWindowLongW(window, GWL_STYLE),
            (unsigned long)GetWindowLongW(window, GWL_EXSTYLE), cls);
    return TRUE;
}

static BOOL CALLBACK layout_top(HWND window, LPARAM data)
{
    struct layout_context *context = (struct layout_context *)data;
    DWORD pid = 0;
    GetWindowThreadProcessId(window, &pid);
    if (pid != context->pid) return TRUE;
    if (!layout_window(window, data)) return FALSE;
    EnumChildWindows(window, layout_window, data);
    return context->count < 2048;
}

struct existing_frame { HWND window; unsigned count; };
static BOOL CALLBACK find_existing_frame(HWND window, LPARAM data)
{
    struct existing_frame *result = (struct existing_frame *)data;
    DWORD pid = 0;
    wchar_t image[32768];
    DWORD length = sizeof(image) / sizeof(image[0]);
    LONG style = GetWindowLongW(window, GWL_STYLE);
    if (GetWindow(window, GW_OWNER) || !(style & WS_THICKFRAME) ||
        GetAncestor(window, GA_ROOT) != window) return TRUE;
    /* SolidWorks also owns hidden WPF, property-browser and Chromium roots
       with thick frames. Only its model frame has this direct client. Keep
       hidden/minimized model frames eligible for an explicit desktop launch. */
    if (!FindWindowExW(window, NULL, L"swMdiClient", NULL)) return TRUE;
    GetWindowThreadProcessId(window, &pid);
    HANDLE process = OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, FALSE, pid);
    if (!process) return TRUE;
    BOOL queried = QueryFullProcessImageNameW(process, 0, image, &length);
    CloseHandle(process);
    if (!queried) return TRUE;
    wchar_t *name = wcsrchr(image, L'\\');
    if (wcscmp(name ? name + 1 : image, L"SLDWORKS.exe")) return TRUE;
    result->window = window;
    result->count++;
    return TRUE;
}

static int show_existing(void)
{
    struct existing_frame frame = {NULL, 0};
    EnumWindows(find_existing_frame, (LPARAM)&frame);
    if (frame.count != 1) return 1;
    /* No commands or dialog acceptance. This path is used only when the user
       explicitly launches an empty desktop shortcut for the existing app. */
    ShowWindowAsync(frame.window, IsIconic(frame.window) ? SW_RESTORE : SW_SHOW);
    SetForegroundWindow(frame.window);
    return 0;
}

struct welcome_context { HWND frame, window; DWORD pid; unsigned count; };
static BOOL CALLBACK find_welcome(HWND window, LPARAM data)
{
    struct welcome_context *context = (struct welcome_context *)data;
    DWORD pid = 0;
    wchar_t cls[128];
    GetWindowThreadProcessId(window, &pid);
    if (pid != context->pid || !IsWindowVisible(window) ||
        GetWindow(window, GW_OWNER) != context->frame) return TRUE;
    if (!GetClassNameW(window, cls, 128) || wcscmp(cls, L"swWelcomeScreen")) return TRUE;
    context->window = window;
    context->count++;
    return TRUE;
}

/* Only the modeless welcome screen owned by the selected model frame is
 * eligible. License/error dialogs and other owners are never accepted. */
static int dismiss_welcome(HWND frame)
{
    struct welcome_context context = {frame, NULL, 0, 0};
    GetWindowThreadProcessId(frame, &context.pid);
    EnumWindows(find_welcome, (LPARAM)&context);
    if (!context.count) return 3;
    if (context.count != 1) return 1;
    DWORD_PTR result;
    if (!SendMessageTimeoutW(context.window, WM_CLOSE, 0, 0,
                             SMTO_ABORTIFHUNG, 2000, &result)) return 1;
    /* The actual screen handles WM_CLOSE asynchronously. Send once only. */
    for (unsigned i = 0; i < 60 && IsWindowVisible(context.window); i++) Sleep(50);
    if (IsWindowVisible(context.window)) return 1;
    puts("{\"startup_welcome_dismissed\":true}");
    return 0;
}

static int dismiss_startup_welcome(void)
{
    HWND selected = NULL;
    for (unsigned i = 0; i < 600; i++) {
        struct existing_frame frame = {NULL, 0};
        EnumWindows(find_existing_frame, (LPARAM)&frame);
        if (frame.count > 1) return 1;
        if (selected && (frame.count != 1 || frame.window != selected)) return 1;
        if (frame.count == 1) {
            selected = frame.window;
            int result = dismiss_welcome(selected);
            if (result != 3) return result;
        }
        Sleep(100);
    }
    puts("{\"startup_welcome_dismissed\":false,\"welcome_not_observed\":true}");
    return selected ? 0 : 1;
}

int wmain(int argc, wchar_t **argv)
{
    if (argc == 2 && !wcscmp(argv[1], L"show-existing")) return show_existing();
    if (argc == 2 && !wcscmp(argv[1], L"dismiss-startup-welcome")) return dismiss_startup_welcome();
    if (argc == 4 && !wcscmp(argv[1], L"prepare-workspace")) {
        wchar_t *end;
        HWND window = (HWND)(ULONG_PTR)wcstoul(argv[2], &end, 16);
        if (!window || *end) return 2;
        DWORD wanted = wcstoul(argv[3], &end, 10);
        if (!wanted || *end) return 2;
        return prepare_workspace(window, wanted);
    }
    if (argc == 5 && !wcscmp(argv[1], L"command")) {
        wchar_t *end;
        HWND window = (HWND)(ULONG_PTR)wcstoul(argv[2], &end, 16);
        if (!window || *end) return 2;
        DWORD wanted = wcstoul(argv[3], &end, 10), owner = 0;
        if (!wanted || *end) return 2;
        unsigned long command = wcstoul(argv[4], &end, 10);
        if (!command || command > 65535 || *end) return 2;
        GetWindowThreadProcessId(window, &owner);
        if (owner != wanted || !IsWindowVisible(window) || GetAncestor(window, GA_ROOT) != window)
            return 1;
        DWORD_PTR result;
        return SendMessageTimeoutW(window, WM_COMMAND, MAKEWPARAM(command, 0), 0,
                SMTO_ABORTIFHUNG, 2000, &result) ? 0 : 1;
    }
    if (argc == 3 && !wcscmp(argv[1], L"layout")) {
        wchar_t *end;
        struct layout_context context = {wcstoul(argv[2], &end, 10), 0};
        if (!context.pid || *end) return 2;
        EnumWindows(layout_top, (LPARAM)&context);
        if (context.count >= 2048) {
            fputs("Window layout exceeded 2048 entries\n", stderr);
            return 1;
        }
        return context.count ? 0 : 1;
    }
    if (argc == 5 && !wcscmp(argv[1], L"capture")) {
        wchar_t *end;
        ULONG_PTR handle = wcstoul(argv[2], &end, 16);
        if (!handle || *end) return 2;
        DWORD pid = wcstoul(argv[3], &end, 10);
        if (!pid || *end) return 2;
        return capture((HWND)handle, pid, argv[4]);
    }
    if (argc == 3 && !wcscmp(argv[1], L"click")) {
        HWND window = (HWND)(ULONG_PTR)wcstoul(argv[2], NULL, 16);
        DWORD_PTR result;
        return SendMessageTimeoutW(window, BM_CLICK, 0, 0, SMTO_ABORTIFHUNG, 2000, &result) ? 0 : 1;
    }
    if (argc == 3 && !wcscmp(argv[1], L"close")) {
        HWND window = (HWND)(ULONG_PTR)wcstoul(argv[2], NULL, 16);
        return PostMessageW(window, WM_CLOSE, 0, 0) ? 0 : 1;
    }
    EnumWindows(top, argc > 1 ? wcstoul(argv[1], NULL, 10) : 0);
    return 0;
}
