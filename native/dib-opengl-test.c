/* Render into synthetic DIBs to isolate shaded-PDF bitmap corruption. */
#include <windows.h>
#include <GL/gl.h>
#include <stdio.h>
#include <stdlib.h>

static int probe(int width, int bpp, int draw)
{
    BITMAPINFO info = {0};
    void *bits = NULL;
    const int height = 8;
    int stride = ((width * bpp + 31) / 32) * 4;
    HDC dc = CreateCompatibleDC(NULL);
    info.bmiHeader.biSize = sizeof(BITMAPINFOHEADER);
    info.bmiHeader.biWidth = width;
    info.bmiHeader.biHeight = height;
    info.bmiHeader.biPlanes = 1;
    info.bmiHeader.biBitCount = bpp;
    info.bmiHeader.biCompression = BI_RGB;
    HBITMAP bitmap = CreateDIBSection(dc, &info, DIB_RGB_COLORS, &bits, NULL, 0);
    if (!dc || !bitmap || !bits) return 2;
    HGDIOBJ old = SelectObject(dc, bitmap);
    PIXELFORMATDESCRIPTOR wanted = {0}, actual = {0};
    wanted.nSize = sizeof(wanted);
    wanted.nVersion = 1;
    wanted.dwFlags = PFD_DRAW_TO_BITMAP | PFD_SUPPORT_OPENGL | PFD_SUPPORT_GDI;
    wanted.iPixelType = PFD_TYPE_RGBA;
    wanted.cColorBits = bpp;
    wanted.cRedBits = wanted.cGreenBits = wanted.cBlueBits = 8;
    wanted.cRedShift = 16;
    wanted.cGreenShift = 8;
    wanted.cBlueShift = 0;
    wanted.cDepthBits = 24;
    int format = ChoosePixelFormat(dc, &wanted);
    if (!format || !DescribePixelFormat(dc, format, sizeof(actual), &actual) ||
        !SetPixelFormat(dc, format, &wanted)) return 2;
    HGLRC context = wglCreateContext(dc);
    if (!context || !wglMakeCurrent(dc, context)) return 2;
    glViewport(0, 0, width, height);
    glClearColor(0.5f, 0.5f, 0.5f, 1.0f);
    glClear(GL_COLOR_BUFFER_BIT);
    if (draw) {
        if (draw == 2) {
            glEnable(GL_BLEND);
            glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA);
        }
        glColor4f(0.5f, 0.5f, 0.5f, draw == 2 ? 0.5f : 1.0f);
        glBegin(GL_QUADS);
        glVertex2f(-1.0f, -1.0f);
        glVertex2f(1.0f, -1.0f);
        glVertex2f(1.0f, 1.0f);
        glVertex2f(-1.0f, 1.0f);
        glEnd();
    }
    glFinish();
    GLenum error = glGetError();
    unsigned raw_bad = 0;
    unsigned char *pixels = bits;
    for (int y = 0; y < height; y++)
        for (int x = 0; x < width; x++)
            for (int channel = 0; channel < 3; channel++) {
                int color = pixels[y * stride + x * (bpp / 8) + channel];
                if (color < 127 || color > 128) raw_bad++;
            }
    info.bmiHeader.biBitCount = 24;
    int output_stride = ((width * 24 + 31) / 32) * 4;
    unsigned char *output = calloc(height, output_stride);
    int lines = GetDIBits(dc, bitmap, 0, height, output, &info, DIB_RGB_COLORS);
    unsigned converted_bad = 0;
    for (int y = 0; y < height; y++)
        for (int x = 0; x < width * 3; x++) {
            int color = output[y * output_stride + x];
            if (color < 127 || color > 128) converted_bad++;
        }
    printf("{\"width\":%d,\"bpp\":%d,\"draw\":%d,\"format\":%d,\"format_bpp\":%u,"
           "\"gl_error\":%u,\"raw_bad\":%u,\"converted_bad\":%u,\"lines\":%d,"
           "\"renderer\":\"%s\"}\n",
           width, bpp, draw, format, actual.cColorBits, error, raw_bad, converted_bad, lines,
           glGetString(GL_RENDERER));
    free(output);
    wglMakeCurrent(NULL, NULL);
    wglDeleteContext(context);
    SelectObject(dc, old);
    DeleteObject(bitmap);
    DeleteDC(dc);
    return error || raw_bad || converted_bad || lines != height;
}
int main(void)
{
    int result = 0;
    WNDCLASSW cls = {0};
    cls.lpfnWndProc = DefWindowProcW;
    cls.lpszClassName = L"SolidWorksWineGLProbe";
    if (!RegisterClassW(&cls)) return 2;
    HWND window = CreateWindowW(cls.lpszClassName, L"", WS_OVERLAPPEDWINDOW,
        0, 0, 64, 64, NULL, NULL, NULL, NULL);
    HDC dc = GetDC(window);
    PIXELFORMATDESCRIPTOR pfd = {0};
    pfd.nSize = sizeof(pfd);
    pfd.nVersion = 1;
    pfd.dwFlags = PFD_DRAW_TO_WINDOW | PFD_SUPPORT_OPENGL | PFD_DOUBLEBUFFER;
    pfd.iPixelType = PFD_TYPE_RGBA;
    pfd.cColorBits = 24;
    int format = ChoosePixelFormat(dc, &pfd);
    if (!format || !SetPixelFormat(dc, format, &pfd)) return 2;
    HGLRC context = wglCreateContext(dc);
    if (!context || !wglMakeCurrent(dc, context)) return 2;
    printf("{\"window_renderer\":\"%s\",\"window_version\":\"%s\"}\n",
        glGetString(GL_RENDERER), glGetString(GL_VERSION));
    wglMakeCurrent(NULL, NULL);
    wglDeleteContext(context);
    ReleaseDC(window, dc);
    DestroyWindow(window);
    UnregisterClassW(cls.lpszClassName, NULL);
    const int widths[] = {64, 65, 66, 67, 648, 649, 650, 651};
    for (unsigned i = 0; i < sizeof(widths) / sizeof(widths[0]); i++)
        for (int bpp = 24; bpp <= 32; bpp += 8)
            for (int draw = 0; draw <= 2; draw++) result |= probe(widths[i], bpp, draw);
    return result;
}
