# Security Policy

## Reporting a Vulnerability

Please do **not** open a public GitHub issue for security vulnerabilities.

Report vulnerabilities privately through **GitHub Private Vulnerability Reporting** in the repository's **Security** tab (`Security -> Advisories -> Report a vulnerability`).

## Scope & Design Principles

- `muos-theme-lint` rejects XML `DOCTYPE` and `ENTITY` declarations before parsing SVG files, flags external `href`/`xlink:href` references, and runs optional rasterizers (`rsvg-convert` / `plutosvg`) with argv lists and no `shell=True`.
