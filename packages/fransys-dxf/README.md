# fransys-dxf

A finished page SVG as DXF bytes, with one block per distinct symbol: `page_dxf(svg, cap_ratio)`.

It reads the SVG that `fransys-render` writes and imports no workspace package. Its own library is `ezdxf`. The facade calls it with `[export] page_dxf = true`.
