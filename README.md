# AniBrary (tooler)

`tooler.py` is a small terminal anime downloader. It searches for titles, downloads episodes via [`reanimdl`](https://pypi.org/project/reanimdl/), and can then upload the finished files to your own server over SFTP.

## Features

- Interactive menu with a colored, centered terminal UI
- Anime search with selection by number or ID
- Episode selection: `all`, ranges like `1-3,7`, or `latest` (the newest *n* episodes)
- Audio track: English dub, subtitles (Japanese), or dual
- Quality (`1080` / `720` / `480`) and output folder adjustable per download
- Optional SFTP upload over SSH into a subfolder per anime title
- Settings are stored in `config.json`

## Requirements

- Python 3.8 or newer
- [`reanimdl`](https://pypi.org/project/reanimdl/) (the actual downloader)
- [`paramiko`](https://pypi.org/project/paramiko/) (for the SSH/SFTP upload; the script exits without this module)
- Optional: `pyfiglet`

```bash
python -m pip install reanimdl paramiko
```

## Usage

```bash
python tooler.py
```

The dashboard offers three options:

1. **Discover & download anime**: enter a search term, pick a result, then choose episodes, audio, quality, and output folder. The download starts afterwards.
2. **Settings**: edit the output folder, quality, and SSH details. Press Enter to keep the current value.
3. **Quit**

## Configuration

`config.json` lives next to `tooler.py`:

```json
{
    "output_dir": "",
    "quality": "",
    "ssh_host": "",
    "ssh_port": "",
    "ssh_user": "",
    "ssh_path": ""
}
```

| Key          | Meaning                                                  |
|--------------|----------------------------------------------------------|
| `output_dir` | Local output folder for downloads                        |
| `quality`    | Default quality, e.g. `1080`, `720`, or `480`            |
| `ssh_host`   | IP or hostname of the server                             |
| `ssh_port`   | SSH port (default `22`)                                  |
| `ssh_user`   | Username on the server                                   |
| `ssh_path`   | Base path on the server, e.g. `/home/user/anime`         |

If the file is missing or unreadable, the script falls back to the defaults: `~/Videos/Anime`, quality `1080`, and port `22`. If the file exists but is filled with empty values as above, set `output_dir` and `quality` via **Settings**.

## SSH upload

After a download, the script asks whether to sync the new `.mkv` files to the server. The upload only runs if `ssh_host`, `ssh_user`, and `ssh_path` are set.

- The password is requested on every upload and is **not** stored.
- `<ssh_path>/<anime title>/` is created on the server if it doesn't exist.
- After a successful upload, the **local file is deleted**.
- On errors (e.g. wrong password), the local files are kept.

## Notes

- "New" files are `.mkv` files in the output folder that were created or modified since the download started.
- Only password login is supported, no SSH keys.
- The remote folder is created only one level deep; `ssh_path` must already exist on the server.

## Legal

Only download content you have the rights or permission to access. You are responsible for complying with applicable law and the terms of the respective source.
