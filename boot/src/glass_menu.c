/* SPDX-License-Identifier: GPL-3.0-or-later
 * Glass menu for GRUB 2.06 x86_64 EFI. Keeps the installed boot entries intact.
 */
#include <grub/dl.h>
#include <grub/command.h>
#include <grub/env.h>
#include <grub/menu.h>
#include <grub/err.h>
#include <grub/misc.h>
#include <grub/mm.h>
#include <grub/term.h>
#include <grub/video.h>
#include <grub/bitmap.h>
#include <grub/bitmap_scale.h>

GRUB_MOD_LICENSE ("GPLv3+");
static const char module_name[] __attribute__((used,section(".modname"))) = "glass_menu";
static const char module_deps[] __attribute__((used,section(".moddeps"))) = "bitmap\0bitmap_scale\0video\0png\0normal";
static grub_command_t command;

static unsigned int next_choice (unsigned int choice) { return (choice + 1) % 4; }

static grub_err_t
show_choice (const char *directory, unsigned int selected,
             struct grub_video_bitmap **cache, unsigned int width, unsigned int height)
{
  grub_err_t err;
  unsigned int draw_width = width, draw_height = height;
  unsigned int x, y;
  struct grub_video_bitmap *source = 0;
  char *path;
  if ((grub_uint64_t)width * 1080 > (grub_uint64_t)height * 1920)
    draw_width = height * 1920 / 1080;
  else
    draw_height = width * 1080 / 1920;
  x = (width - draw_width) / 2;
  y = (height - draw_height) / 2;
  if (!cache[selected])
    {
      path = grub_xasprintf ("%s/state%u.png", directory, selected);
      if (!path) return grub_errno;
      err = grub_video_bitmap_load (&source, path);
      grub_free (path);
      if (err) return err;
      err = grub_video_bitmap_create_scaled (&cache[selected], draw_width, draw_height,
                                             source, GRUB_VIDEO_BITMAP_SCALE_METHOD_BEST);
      grub_video_bitmap_destroy (source);
      if (err) return err;
    }
  err = grub_video_set_active_render_target (GRUB_VIDEO_RENDER_TARGET_DISPLAY);
  if (err) return err;
  grub_video_fill_rect (grub_video_map_rgb (0, 0, 0), 0, 0, width, height);
  err = grub_video_blit_bitmap (cache[selected], GRUB_VIDEO_BLIT_REPLACE, x, y, 0, 0,
                                draw_width, draw_height);
  if (err) return err;
  return grub_video_swap_buffers ();
}

/* If an OS ID changes, fall back to the standard GRUB menu instead of
 * accidentally booting the default OS for a missing ID. */
static grub_err_t
validate_entries (void)
{
  const char *variables[] = {"glass_linux_id", "glass_windows_id", "glass_advanced_id", "glass_firmware_id"};
  grub_menu_t menu = grub_env_get_menu ();
  grub_menu_entry_t entry;
  const char *id;
  unsigned int i;
  /* The standalone graphics test deliberately has no OS entries. */
  if (!grub_env_get (variables[0])) return GRUB_ERR_NONE;
  if (!menu) return grub_error (GRUB_ERR_BAD_ARGUMENT, "boot entries are unavailable");
  for (i = 0; i < 4; i++)
    {
      id = grub_env_get (variables[i]);
      if (!id) return grub_error (GRUB_ERR_BAD_ARGUMENT, "missing glass entry ID");
      for (entry = menu->entry_list; entry; entry = entry->next)
        if (entry->id && grub_strcmp (entry->id, id) == 0) break;
      if (!entry) return grub_error (GRUB_ERR_BAD_ARGUMENT, "a glass boot entry changed; use the original menu");
    }
  return GRUB_ERR_NONE;
}

/* Normal GRUB auto-selects a submenu's first entry when timeout=0.
 * Reset its nested timeout before the existing submenu source runs, so the
 * Advanced choice actually opens recovery/kernel choices and waits there.
 */
static grub_err_t
prepare_advanced (void)
{
  grub_menu_t menu = grub_env_get_menu ();
  grub_menu_entry_t entry;
  const char *id = grub_env_get ("glass_advanced_id");
  char *source;
  if (!menu || !id)
    return grub_error (GRUB_ERR_BAD_ARGUMENT, "advanced entry is unavailable");
  for (entry = menu->entry_list; entry; entry = entry->next)
    if (entry->submenu && entry->id && grub_strcmp (entry->id, id) == 0)
      {
        source = grub_xasprintf ("set timeout=-1\n%s", entry->sourcecode);
        if (!source) return grub_errno;
        grub_free ((void *)entry->sourcecode);
        entry->sourcecode = source;
        return GRUB_ERR_NONE;
      }
  return grub_error (GRUB_ERR_BAD_ARGUMENT, "advanced entry was not found");
}

static grub_err_t
glass_menu (grub_command_t cmd __attribute__((unused)), int argc, char **argv)
{
  const char *choices[] = {"linux", "windows", "advanced", "firmware"};
  const char *mode = grub_env_get ("gfxmode");
  struct grub_video_mode_info info;
  struct grub_video_bitmap *cache[4] = {0, 0, 0, 0};
  grub_err_t err;
  unsigned int selected = 0, i;
  int key;
  if (argc != 1) return grub_error (GRUB_ERR_BAD_ARGUMENT, "glass_menu needs the artwork directory");
  grub_env_set ("glass_choice", "fallback");
  err = validate_entries ();
  if (err) return err;
  err = grub_video_set_mode (mode ? mode : "auto", GRUB_VIDEO_MODE_TYPE_PURE_TEXT, 0);
  if (err) return err;
  err = grub_video_get_info (&info);
  if (err) goto done;
  err = show_choice (argv[0], selected, cache, info.width, info.height);
  if (err) goto done;
  for (;;)
    {
      key = grub_getkey ();
      if (key == GRUB_TERM_KEY_RIGHT || key == GRUB_TERM_KEY_DOWN || key == '\t')
        selected = next_choice (selected);
      else if (key == GRUB_TERM_KEY_LEFT || key == GRUB_TERM_KEY_UP)
        selected = (selected + 3) % 4;
      else if (key == '\n' || key == '\r')
        {
          if (selected == 2)
            { err = prepare_advanced (); if (err) break; }
          err = grub_env_set ("glass_choice", choices[selected]);
          break;
        }
      else if (key == GRUB_TERM_ESC)
        { err = GRUB_ERR_NONE; break; }
      else
        continue;
      err = show_choice (argv[0], selected, cache, info.width, info.height);
      if (err) break;
    }
 done:
  for (i = 0; i < 4; i++) if (cache[i]) grub_video_bitmap_destroy (cache[i]);
  grub_video_restore ();
  return err;
}

GRUB_MOD_INIT (glass_menu)
{
  command = grub_register_command ("glass_menu", glass_menu, "DIRECTORY",
                                  "Right arrow cycles four glass choices; Enter selects; Esc opens the original menu.");
}
GRUB_MOD_FINI (glass_menu) { grub_unregister_command (command); }
