/* Read menu command IDs from a resource module without executing that module. */
#ifndef UNICODE
#define UNICODE
#endif
#include <windows.h>
#include <stdio.h>
#include <wchar.h>
#include <wctype.h>

struct probe { const wchar_t *needle; unsigned int count; };

static int matches(const wchar_t *text, const wchar_t *needle)
{
    for (; *text; text++) {
        const wchar_t *a = text, *b = needle;
        while (*a && *b && towlower(*a) == towlower(*b)) { a++; b++; }
        if (!*b) return 1;
    }
    return 0;
}

static void inspect(HMENU menu, struct probe *probe, unsigned int depth)
{
    if (depth > 16 || probe->count >= 20000) return;
    int count = GetMenuItemCount(menu);
    for (int i = 0; i < count && probe->count < 20000; i++) {
        wchar_t label[256] = L"";
        MENUITEMINFOW item = {0};
        item.cbSize = sizeof(item);
        item.fMask = MIIM_STRING | MIIM_ID | MIIM_SUBMENU;
        item.dwTypeData = label;
        item.cch = 256;
        if (!GetMenuItemInfoW(menu, i, TRUE, &item)) continue;
        probe->count++;
        if (matches(label, probe->needle)) wprintf(L"%u\t%ls\n", item.wID, label);
        if (item.hSubMenu) inspect(item.hSubMenu, probe, depth + 1);
    }
}

static BOOL CALLBACK resource(HMODULE module, const wchar_t *type, wchar_t *name, LONG_PTR data)
{
    (void)type;
    struct probe *probe = (struct probe *)data;
    HMENU menu = LoadMenuW(module, name);
    if (menu) { inspect(menu, probe, 0); DestroyMenu(menu); }
    return probe->count < 20000;
}

int wmain(int argc, wchar_t **argv)
{
    if (argc != 3 || !*argv[2]) return 2;
    struct probe probe = {argv[2], 0};
    HMODULE module = LoadLibraryExW(argv[1], NULL, LOAD_LIBRARY_AS_DATAFILE);
    if (!module) { fputs("Cannot load resource module\n", stderr); return 1; }
    EnumResourceNamesW(module, RT_MENU, resource, (LONG_PTR)&probe);
    FreeLibrary(module);
    fprintf(stderr, "Inspected %u menu entries\n", probe.count);
    return probe.count < 20000 ? 0 : 1;
}
