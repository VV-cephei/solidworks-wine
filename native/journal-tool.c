#ifndef UNICODE
#define UNICODE
#endif
#define _WIN32_WINNT 0x0600
#include <windows.h>
#include <shlobj.h>
#include <objbase.h>
#include <stdio.h>
#include <wchar.h>
#include <stdlib.h>

/* Only the documented journal-folder preference is changed. Every launch gets
 * a fresh folder, retaining all old journals and an exact preference rollback.
 * No activation, template, model or autorecovery preference is read or written. */
static const wchar_t key_name[] = L"Software\\SolidWorks\\SOLIDWORKS 2026\\ExtReferences";
static const wchar_t value_name[] = L"SolidWorks Journal Folders";

static BOOL write_text(HANDLE file, const wchar_t *text)
{
    DWORD bytes = (DWORD)(wcslen(text) * sizeof(wchar_t)), written;
    return WriteFile(file, text, bytes, &written, NULL) && written == bytes;
}

int wmain(int argc, wchar_t **argv)
{
    if (argc != 2 || wcscmp(argv[1], L"prepare")) return 2;
    wchar_t appdata[MAX_PATH], parent[MAX_PATH], folder[MAX_PATH], backup[MAX_PATH];
    wchar_t guid_text[40], old_value[32768] = L"";
    HKEY key = NULL;
    HANDLE file = INVALID_HANDLE_VALUE;
    DWORD bytes = sizeof(old_value), type = 0;
    GUID guid;
    int result = 1;
    if (FAILED(SHGetFolderPathW(NULL, CSIDL_APPDATA, NULL, SHGFP_TYPE_CURRENT, appdata)) ||
        FAILED(CoCreateGuid(&guid)) || !StringFromGUID2(&guid, guid_text, 40)) goto done;
    if (swprintf(parent, MAX_PATH, L"%ls\\SOLIDWORKS\\SOLIDWORKS 2026\\WineJournals", appdata) < 0 ||
        swprintf(folder, MAX_PATH, L"%ls\\%ls", parent, guid_text) < 0 ||
        swprintf(backup, MAX_PATH, L"%ls\\previous-journal.reg", folder) < 0) goto done;
    /* Refuse a non-SZ preference rather than silently changing its type. */
    if (RegCreateKeyExW(HKEY_CURRENT_USER, key_name, 0, NULL, 0,
                        KEY_QUERY_VALUE | KEY_SET_VALUE, NULL, &key, NULL) != ERROR_SUCCESS) goto done;
    LONG query = RegQueryValueExW(key, value_name, NULL, &type, (BYTE *)old_value, &bytes);
    if (query != ERROR_FILE_NOT_FOUND &&
        (query != ERROR_SUCCESS || type != REG_SZ || bytes >= sizeof(old_value))) goto done;
    old_value[sizeof(old_value) / sizeof(old_value[0]) - 1] = 0;
    int created = SHCreateDirectoryExW(NULL, parent, NULL);
    if (created != ERROR_SUCCESS && created != ERROR_ALREADY_EXISTS && created != ERROR_FILE_EXISTS)
        goto done;
    if (!CreateDirectoryW(folder, NULL)) goto done;
    file = CreateFileW(backup, GENERIC_WRITE, 0, NULL, CREATE_NEW, FILE_ATTRIBUTE_NORMAL, NULL);
    if (file == INVALID_HANDLE_VALUE) goto done;
    if (!write_text(file, L"\xfeffWindows Registry Editor Version 5.00\r\n\r\n"
                          L"[HKEY_CURRENT_USER\\Software\\SolidWorks\\SOLIDWORKS 2026\\ExtReferences]\r\n"
                          L"\"SolidWorks Journal Folders\"=")) goto done;
    if (query == ERROR_FILE_NOT_FOUND) {
        if (!write_text(file, L"-\r\n")) goto done;
    } else {
        if (!write_text(file, L"\"")) goto done;
        for (const wchar_t *p = old_value; *p; ++p) {
            wchar_t character[2] = {*p, 0};
            if ((*p == L'\\' || *p == L'\"') && !write_text(file, L"\\")) goto done;
            if (!write_text(file, character)) goto done;
        }
        if (!write_text(file, L"\"\r\n")) goto done;
    }
    if (!FlushFileBuffers(file)) goto done;
    CloseHandle(file); file = INVALID_HANDLE_VALUE;
    if (RegSetValueExW(key, value_name, 0, REG_SZ, (BYTE *)folder,
                        (DWORD)((wcslen(folder) + 1) * sizeof(wchar_t))) != ERROR_SUCCESS) goto done;
    wprintf(L"Prepared private journal folder: %ls\nPreference rollback: %ls\n", folder, backup);
    result = 0;
done:
    if (file != INVALID_HANDLE_VALUE) CloseHandle(file);
    if (key) RegCloseKey(key);
    if (result) fputs("Could not prepare the journal folder; application was not launched\n", stderr);
    return result;
}
