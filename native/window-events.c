/* Read-only X11 observation of one Linux process. Never reads window names,
 * keyboard events, clipboard contents, or pixels; never changes geometry. */
#define _POSIX_C_SOURCE 200809L
#include <X11/Xlib.h>
#include <X11/Xatom.h>
#include <stdio.h>
#include <stdlib.h>
#include <poll.h>
#include <time.h>

static Display *display;
static Atom pid_atom;
static unsigned long wanted,area,examined;
static Window frame;
static unsigned errors;
static int xerror(Display *d,XErrorEvent *e) { (void)d;(void)e;errors++;return 0; }
static void inspect(Window window,unsigned depth)
{
    if(depth>4 || ++examined>8192) return;
    Atom type;int format;unsigned long items,left;unsigned char *data=NULL;
    if(XGetWindowProperty(display,window,pid_atom,0,1,False,XA_CARDINAL,&type,&format,&items,&left,&data)==Success &&
       type==XA_CARDINAL && format==32 && items==1 && *(unsigned long *)data==wanted) {
        XWindowAttributes attrs;
        if(XGetWindowAttributes(display,window,&attrs) && attrs.map_state==IsViewable) {
            unsigned long size=(unsigned long)attrs.width*attrs.height;
            if(size>area) {area=size;frame=window;}
        }
    }
    if(data) XFree(data);
    Window root,parent,*children=NULL;unsigned count=0;
    if(XQueryTree(display,window,&root,&parent,&children,&count))
        for(unsigned i=0;i<count;i++) inspect(children[i],depth+1);
    if(children) XFree(children);
}
static int focus_inside(void)
{
    Window focus;int revert;XGetInputFocus(display,&focus,&revert);
    for(unsigned i=0;i<32 && focus>PointerRoot;i++) {
        if(focus==frame) return 1;
        Window root,parent,*children=NULL;unsigned count;
        int valid=XQueryTree(display,focus,&root,&parent,&children,&count);
        if(children) XFree(children);
        if(!valid || parent==focus) break;
        focus=parent;
    }
    return 0;
}
static unsigned long elapsed(struct timespec start)
{
    struct timespec now;clock_gettime(CLOCK_MONOTONIC,&now);
    return (unsigned long)((now.tv_sec-start.tv_sec)*1000+(now.tv_nsec-start.tv_nsec)/1000000);
}
int main(int argc,char **argv)
{
    if(argc<2 || argc>3 || !(wanted=strtoul(argv[1],NULL,10))) return 2;
    unsigned long duration=argc==3?strtoul(argv[2],NULL,10):60000;
    if(duration<1000 || duration>60000 || !(display=XOpenDisplay(NULL))) return 2;
    XSetErrorHandler(xerror);pid_atom=XInternAtom(display,"_NET_WM_PID",False);
    inspect(DefaultRootWindow(display),0);
    if(!frame) {XCloseDisplay(display);return 3;}
    XSelectInput(display,frame,StructureNotifyMask|ExposureMask|FocusChangeMask);XSync(display,False);
    printf("{\"linux_pid\":%lu,\"window\":%lu,\"area\":%lu,\"duration_ms\":%lu}\n",wanted,frame,area,duration);fflush(stdout);
    unsigned counts[LASTEvent]={0},changes=0;int previous=focus_inside(),destroyed=0;
    struct timespec start;clock_gettime(CLOCK_MONOTONIC,&start);
    while(elapsed(start)<duration && !destroyed) {
        while(XPending(display)) {
            XEvent event;XNextEvent(display,&event);
            if(event.type<LASTEvent) counts[event.type]++;
            if(event.type==DestroyNotify) destroyed=1;
        }
        if(destroyed) break;
        int current=focus_inside();if(current!=previous) {changes++;previous=current;}
        struct pollfd fd={ConnectionNumber(display),POLLIN,0};poll(&fd,1,100);
    }
    XWindowAttributes final;
    int exists=!destroyed && XGetWindowAttributes(display,frame,&final);
    printf("{\"elapsed_ms\":%lu,\"focus_changes\":%u,\"focus_in\":%u,\"focus_out\":%u,"
           "\"map\":%u,\"unmap\":%u,\"configure\":%u,\"expose\":%u,\"destroy\":%u,"
           "\"window_exists\":%s,\"window_mapped\":%s,\"x_errors\":%u}\n",
           elapsed(start),changes,counts[FocusIn],counts[FocusOut],counts[MapNotify],counts[UnmapNotify],
           counts[ConfigureNotify],counts[Expose],counts[DestroyNotify],exists?"true":"false",
           exists && final.map_state==IsViewable?"true":"false",errors);
    XCloseDisplay(display);return 0;
}
