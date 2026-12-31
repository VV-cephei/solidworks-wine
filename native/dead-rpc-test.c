/* Synthetic only: run as SLDWORKS.exe in an isolated prefix/display. No CAD,
 * registration, proprietary files, or user documents are involved. */
#ifndef UNICODE
#define UNICODE
#endif
#define _WIN32_WINNT 0x0600
#include <windows.h>
#include <rpc.h>
#include <rpcdcep.h>
#include <stdio.h>
#include <string.h>

struct server { HANDLE ready, stop, pipe, client; DWORD timeout; char endpoint[80]; };
static DWORD WINAPI serve(void *data)
{
    struct server *s = data;
    char name[100];
    if (!s->endpoint[0])
        snprintf(s->endpoint, sizeof(s->endpoint), "\\pipe\\OLE_%08lx%08lx",
                 GetCurrentProcessId(), GetCurrentThreadId());
    snprintf(name, sizeof(name), "\\\\.\\pipe\\lrpc\\%s", s->endpoint);
    s->pipe = CreateNamedPipeA(name, PIPE_ACCESS_DUPLEX | FILE_FLAG_OVERLAPPED,
                              PIPE_TYPE_MESSAGE | PIPE_READMODE_MESSAGE,
                              1, 4096, 4096, s->timeout, NULL);
    /* Occupy the only instance, exactly as an abandoned existing RPC
     * connection does. A new connection must see ERROR_PIPE_BUSY. */
    s->client = CreateFileA(name, GENERIC_READ | GENERIC_WRITE, 0, NULL,
                            OPEN_EXISTING, FILE_FLAG_OVERLAPPED, NULL);
    SetEvent(s->ready);
    if (s->stop) WaitForSingleObject(s->stop, INFINITE);
    return 0;
}
static int probe(const char *kind, BOOL alive, const char *endpoint, DWORD timeout,
                 BOOL fast_expected)
{
    struct server s = {0};
    s.ready = CreateEventW(NULL, TRUE, FALSE, NULL);
    s.stop = alive ? CreateEventW(NULL, TRUE, FALSE, NULL) : NULL;
    s.timeout = timeout;
    if (endpoint) lstrcpynA(s.endpoint, endpoint, sizeof(s.endpoint));
    HANDLE thread = CreateThread(NULL, 0, serve, &s, 0, NULL);
    if (!thread || WaitForSingleObject(s.ready, 3000) != WAIT_OBJECT_0 ||
        s.pipe == INVALID_HANDLE_VALUE || s.client == INVALID_HANDLE_VALUE) return 2;
    if (!alive && WaitForSingleObject(thread, 3000) != WAIT_OBJECT_0) return 2;
    RPC_CSTR text = NULL;
    RPC_BINDING_HANDLE binding = NULL;
    RPC_CLIENT_INTERFACE iface = {0};
    iface.Length = sizeof(iface);
    iface.InterfaceId.SyntaxGUID.Data1 = 0x12345678;
    iface.InterfaceId.SyntaxVersion.MajorVersion = 1;
    iface.TransferSyntax.SyntaxGUID.Data1 = 0x8a885d04;
    iface.TransferSyntax.SyntaxVersion.MajorVersion = 2;
    if (RpcStringBindingComposeA(NULL, (RPC_CSTR)"ncalrpc", NULL,
                                 (RPC_CSTR)s.endpoint, NULL, &text) ||
        RpcBindingFromStringBindingA(text, &binding)) return 2;
    RPC_MESSAGE message = {0};
    message.Handle = binding;
    message.RpcInterfaceInformation = &iface;
    message.BufferLength = 16;
    ULONGLONG start = GetTickCount64();
    RPC_STATUS status = I_RpcGetBuffer(&message);
    ULONGLONG elapsed = GetTickCount64() - start;
    if (!status) I_RpcFreeBuffer(&message);
    RpcBindingFree(&binding);
    RpcStringFreeA(&text);
    if (s.stop) { SetEvent(s.stop); WaitForSingleObject(thread, 3000); CloseHandle(s.stop); }
    CloseHandle(thread); CloseHandle(s.ready); CloseHandle(s.client); CloseHandle(s.pipe);
    printf("{\"case\":\"%s\",\"status\":%lu,\"elapsed_ms\":%llu,\"fast_expected\":%s}\n",
           kind, status, elapsed, fast_expected ? "true" : "false");
    return status == RPC_S_SERVER_TOO_BUSY &&
           (fast_expected ? elapsed < 500 : elapsed >= timeout / 2) ? 0 : 1;
}
static DWORD WINAPI watchdog(void *unused)
{
    (void)unused;
    Sleep(15000);
    ExitProcess(100); /* Bounds this synthetic fixture only. */
}
int wmain(int argc, wchar_t **argv)
{
    setvbuf(stdout, NULL, _IONBF, 0);
    HANDLE guard = CreateThread(NULL, 0, watchdog, NULL, 0, NULL);
    if (!guard) return 2;
    CloseHandle(guard);
    BOOL enabled = argc == 2 && (!wcscmp(argv[1], L"1") || !wcscmp(argv[1], L"2"));
    BOOL fast_expected = enabled && !wcscmp(argv[1], L"1");
    SetEnvironmentVariableW(L"SOLIDWORKS_WINE_FAST_DEAD_RPC", enabled ? L"1" : L"0");
    int result = probe("dead_sta", FALSE, NULL, 5000, fast_expected);
    result |= probe("live_sta", TRUE, NULL, 200, FALSE);
    result |= probe("mta_marker", FALSE, "\\pipe\\OLE_000000010000cafe", 200, FALSE);
    result |= probe("non_ole_pipe", FALSE, "\\pipe\\SyntheticOtherEndpoint", 200, FALSE);
    return result;
}
