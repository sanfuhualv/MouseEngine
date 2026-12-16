/* Copyright (c) 2026, CIF3
 * SPDX-License-Identifier: BSD-3-Clause
 *
 * 为 MouseEngine 实现的快速 Windows 光标应用与注册表兜底同步功能。
 *
 * 公共 API：
 *   int me_apply_system_cursors(
 *       const wchar_t **cursor_paths,
 *       int count,
 *       unsigned long *failed_index,
 *       unsigned long *last_error
 *   );
 *
 *   int me_sync_cursor_registry(
 *       const wchar_t **cursor_paths,
 *       int count,
 *       unsigned long *failed_index,
 *       unsigned long *last_error
 *   );
 *
 *   int me_sanitize_cursor_registry(
 *       unsigned long *cleaned_count,
 *       unsigned long *last_error
 *   );
 *
 * cursor_paths 遵循 MouseEngine 中 Python 的 CURSOR_ORDER_MAPPING 顺序。
 * - me_apply_system_cursors 仅修改内存中的系统光标句柄（立即生效、无广播卡顿）；
 *   空字符串会被跳过。SetSystemCursor 会接管成功设置的光标句柄，
 *   因此调用方在此调用之后不得再重复使用这些句柄。
 * - me_sync_cursor_registry 将路径同步写入 HKCU\Control Panel\Cursors
 *   （不调用 SPI_SETCURSORS），作为外部软件触发 SPI_SETCURSORS 恢复时的兜底；
 *   空路径或不存在的文件会写入空字符串，避免残留失效路径导致光标永久不可见。
 * - me_sanitize_cursor_registry 扫描 HKCU\Control Panel\Cursors 的 15 个系统键，
 *   将指向不存在文件的失效路径清空为空字符串。
 */

#ifdef _WIN32
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <wchar.h>

#ifdef _MSC_VER
#pragma comment(lib, "user32.lib")
#pragma comment(lib, "advapi32.lib")
#endif

#define ME_EXPORT __declspec(dllexport)

#define ME_CURSORS_REG_SUBKEY L"Control Panel\\Cursors"
#define ME_REG_PATH_STACK_LEN 1024

#define ME_OCR_NORMAL 32512
#define ME_OCR_IBEAM 32513
#define ME_OCR_WAIT 32514
#define ME_OCR_CROSS 32515
#define ME_OCR_UP 32516
#define ME_OCR_NWPEN 32631
#define ME_OCR_SIZENWSE 32642
#define ME_OCR_SIZENESW 32643
#define ME_OCR_SIZEWE 32644
#define ME_OCR_SIZENS 32645
#define ME_OCR_SIZEALL 32646
#define ME_OCR_NO 32648
#define ME_OCR_HAND 32649
#define ME_OCR_APPSTARTING 32650
#define ME_OCR_HELP 32651

static const DWORD CURSOR_IDS[] = {
    ME_OCR_NORMAL,      /* Arrow */
    ME_OCR_HELP,        /* Help */
    ME_OCR_APPSTARTING, /* AppStarting */
    ME_OCR_WAIT,        /* Wait */
    ME_OCR_CROSS,       /* Crosshair */
    ME_OCR_IBEAM,       /* IBeam */
    ME_OCR_NWPEN,       /* Handwriting / NWPen */
    ME_OCR_NO,          /* No */
    ME_OCR_SIZENS,      /* SizeNS */
    ME_OCR_SIZEWE,      /* SizeWE */
    ME_OCR_SIZENWSE,    /* SizeNWSE */
    ME_OCR_SIZENESW,    /* SizeNESW */
    ME_OCR_SIZEALL,     /* SizeAll */
    ME_OCR_HAND,        /* Hand */
    ME_OCR_UP           /* UpArrow */
};

static const wchar_t *const CURSOR_REG_NAMES[] = {
    L"Arrow",       /* 0: ME_OCR_NORMAL */
    L"Help",        /* 1: ME_OCR_HELP */
    L"AppStarting", /* 2: ME_OCR_APPSTARTING */
    L"Wait",        /* 3: ME_OCR_WAIT */
    L"Crosshair",   /* 4: ME_OCR_CROSS */
    L"IBeam",       /* 5: ME_OCR_IBEAM */
    L"NWPen",       /* 6: ME_OCR_NWPEN (Windows 注册表真实键名为 NWPen) */
    L"No",          /* 7: ME_OCR_NO */
    L"SizeNS",      /* 8: ME_OCR_SIZENS */
    L"SizeWE",      /* 9: ME_OCR_SIZEWE */
    L"SizeNWSE",    /* 10: ME_OCR_SIZENWSE */
    L"SizeNESW",    /* 11: ME_OCR_SIZENESW */
    L"SizeAll",     /* 12: ME_OCR_SIZEALL */
    L"Hand",        /* 13: ME_OCR_HAND */
    L"UpArrow"      /* 14: ME_OCR_UP */
};

static int me_file_exists_w(const wchar_t *path) {
    DWORD attrs;
    if (!path || !path[0]) {
        return 0;
    }
    attrs = GetFileAttributesW(path);
    return (attrs != INVALID_FILE_ATTRIBUTES) && ((attrs & FILE_ATTRIBUTE_DIRECTORY) == 0);
}

static int me_expanded_file_exists_w(const wchar_t *path) {
    wchar_t stack_buf[ME_REG_PATH_STACK_LEN];
    wchar_t *heap_buf = NULL;
    const wchar_t *target = path;
    DWORD needed;
    int exists;

    if (!path || !path[0]) {
        return 0;
    }

    if (wcschr(path, L'%') != NULL) {
        needed = ExpandEnvironmentStringsW(path, stack_buf, ME_REG_PATH_STACK_LEN);
        if (needed > 0 && needed <= ME_REG_PATH_STACK_LEN) {
            target = stack_buf;
        } else if (needed > ME_REG_PATH_STACK_LEN) {
            heap_buf = (wchar_t *)HeapAlloc(GetProcessHeap(), 0, (SIZE_T)needed * sizeof(wchar_t));
            if (heap_buf) {
                DWORD written = ExpandEnvironmentStringsW(path, heap_buf, needed);
                if (written > 0 && written <= needed) {
                    target = heap_buf;
                }
            }
        }
    }

    exists = me_file_exists_w(target);
    if (heap_buf) {
        HeapFree(GetProcessHeap(), 0, heap_buf);
    }
    return exists;
}

ME_EXPORT int me_apply_system_cursors(
    const wchar_t **cursor_paths,
    int count,
    unsigned long *failed_index,
    unsigned long *last_error
) {
    int i;
    const int max_count = (int)(sizeof(CURSOR_IDS) / sizeof(CURSOR_IDS[0]));

    if (failed_index) {
        *failed_index = 0;
    }
    if (last_error) {
        *last_error = 0;
    }
    if (!cursor_paths || count < 0) {
        if (last_error) {
            *last_error = ERROR_INVALID_PARAMETER;
        }
        return 0;
    }
    if (count > max_count) {
        count = max_count;
    }

    for (i = 0; i < count; i++) {
        const wchar_t *path = cursor_paths[i];
        HCURSOR cursor;

        if (!path || !path[0]) {
            continue;
        }

        cursor = LoadCursorFromFileW(path);
        if (!cursor) {
            if (failed_index) {
                *failed_index = (unsigned long)i;
            }
            if (last_error) {
                *last_error = GetLastError();
            }
            return 0;
        }

        if (!SetSystemCursor(cursor, CURSOR_IDS[i])) {
            DWORD err = GetLastError();
            DestroyCursor(cursor);
            if (failed_index) {
                *failed_index = (unsigned long)i;
            }
            if (last_error) {
                *last_error = err;
            }
            return 0;
        }
    }

    return 1;
}

ME_EXPORT int me_sync_cursor_registry(
    const wchar_t **cursor_paths,
    int count,
    unsigned long *failed_index,
    unsigned long *last_error
) {
    int i;
    const int max_count = (int)(sizeof(CURSOR_REG_NAMES) / sizeof(CURSOR_REG_NAMES[0]));
    HKEY hkey = NULL;
    LSTATUS status;

    if (failed_index) {
        *failed_index = 0;
    }
    if (last_error) {
        *last_error = 0;
    }
    if (!cursor_paths || count < 0) {
        if (last_error) {
            *last_error = ERROR_INVALID_PARAMETER;
        }
        return 0;
    }
    if (count > max_count) {
        count = max_count;
    }

    status = RegCreateKeyExW(
        HKEY_CURRENT_USER,
        ME_CURSORS_REG_SUBKEY,
        0,
        NULL,
        REG_OPTION_NON_VOLATILE,
        KEY_SET_VALUE,
        NULL,
        &hkey,
        NULL
    );
    if (status != ERROR_SUCCESS) {
        if (last_error) {
            *last_error = (unsigned long)status;
        }
        return 0;
    }

    for (i = 0; i < count; i++) {
        const wchar_t *path = cursor_paths[i];
        const wchar_t *value_to_write = L"";
        DWORD reg_type = REG_SZ;
        DWORD byte_len;

        if (path && path[0] && me_expanded_file_exists_w(path)) {
            value_to_write = path;
            if (wcschr(value_to_write, L'%') != NULL) {
                reg_type = REG_EXPAND_SZ;
            }
        }

        byte_len = (DWORD)((wcslen(value_to_write) + 1) * sizeof(wchar_t));
        status = RegSetValueExW(
            hkey,
            CURSOR_REG_NAMES[i],
            0,
            reg_type,
            (const BYTE *)value_to_write,
            byte_len
        );
        if (status != ERROR_SUCCESS) {
            RegCloseKey(hkey);
            if (failed_index) {
                *failed_index = (unsigned long)i;
            }
            if (last_error) {
                *last_error = (unsigned long)status;
            }
            return 0;
        }
    }

    RegCloseKey(hkey);
    return 1;
}

ME_EXPORT int me_sanitize_cursor_registry(
    unsigned long *cleaned_count,
    unsigned long *last_error
) {
    int i;
    const int max_count = (int)(sizeof(CURSOR_REG_NAMES) / sizeof(CURSOR_REG_NAMES[0]));
    HKEY hkey = NULL;
    LSTATUS status;
    unsigned long cleaned = 0;

    if (cleaned_count) {
        *cleaned_count = 0;
    }
    if (last_error) {
        *last_error = 0;
    }

    status = RegOpenKeyExW(
        HKEY_CURRENT_USER,
        ME_CURSORS_REG_SUBKEY,
        0,
        KEY_QUERY_VALUE | KEY_SET_VALUE,
        &hkey
    );
    if (status == ERROR_FILE_NOT_FOUND) {
        return 1;
    }
    if (status != ERROR_SUCCESS) {
        if (last_error) {
            *last_error = (unsigned long)status;
        }
        return 0;
    }

    for (i = 0; i < max_count; i++) {
        DWORD reg_type = 0;
        DWORD byte_size = 0;
        wchar_t stack_buf[ME_REG_PATH_STACK_LEN];
        wchar_t *heap_buf = NULL;
        wchar_t *buf = stack_buf;
        DWORD buf_bytes = (DWORD)sizeof(stack_buf);

        status = RegQueryValueExW(hkey, CURSOR_REG_NAMES[i], NULL, &reg_type, NULL, &byte_size);
        if (status == ERROR_FILE_NOT_FOUND) {
            continue;
        }
        if (status != ERROR_SUCCESS) {
            RegCloseKey(hkey);
            if (last_error) {
                *last_error = (unsigned long)status;
            }
            return 0;
        }
        if (reg_type != REG_SZ && reg_type != REG_EXPAND_SZ) {
            continue;
        }
        if (byte_size == 0) {
            continue;
        }

        if (byte_size + sizeof(wchar_t) > buf_bytes) {
            buf_bytes = byte_size + (DWORD)sizeof(wchar_t);
            heap_buf = (wchar_t *)HeapAlloc(GetProcessHeap(), HEAP_ZERO_MEMORY, buf_bytes);
            if (!heap_buf) {
                RegCloseKey(hkey);
                if (last_error) {
                    *last_error = ERROR_OUTOFMEMORY;
                }
                return 0;
            }
            buf = heap_buf;
        } else {
            ZeroMemory(stack_buf, sizeof(stack_buf));
        }

        byte_size = buf_bytes - (DWORD)sizeof(wchar_t);
        status = RegQueryValueExW(hkey, CURSOR_REG_NAMES[i], NULL, &reg_type, (LPBYTE)buf, &byte_size);
        if (status == ERROR_SUCCESS && buf[0] != L'\0' && !me_expanded_file_exists_w(buf)) {
            const wchar_t empty_str[] = L"";
            status = RegSetValueExW(
                hkey,
                CURSOR_REG_NAMES[i],
                0,
                REG_SZ,
                (const BYTE *)empty_str,
                (DWORD)sizeof(empty_str)
            );
            if (status != ERROR_SUCCESS) {
                if (heap_buf) {
                    HeapFree(GetProcessHeap(), 0, heap_buf);
                }
                RegCloseKey(hkey);
                if (last_error) {
                    *last_error = (unsigned long)status;
                }
                return 0;
            }
            cleaned++;
        }

        if (heap_buf) {
            HeapFree(GetProcessHeap(), 0, heap_buf);
        }
    }

    RegCloseKey(hkey);
    if (cleaned_count) {
        *cleaned_count = cleaned;
    }
    return 1;
}

#endif
