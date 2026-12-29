{ pkgs ? import <nixpkgs> { } }:

pkgs.mkShell {
  packages = with pkgs; [
    cmake
    ninja
    gcc14
    curl
    wxGTK32
    pkg-config
    gtk3
    gsettings-desktop-schemas
    adwaita-icon-theme
    hicolor-icon-theme
    gdk-pixbuf
    librsvg
    glib-networking
    dconf
    shared-mime-info
  ];

  shellHook = ''
    # Schema layout is …/gsettings-schemas/<drv-name>/glib-2.0/schemas (not gtk-3.0 / bare -49.1).
    export GSETTINGS_SCHEMA_DIR="${pkgs.gsettings-desktop-schemas}/share/gsettings-schemas/${pkgs.gsettings-desktop-schemas.name}/glib-2.0/schemas:${pkgs.gtk3}/share/gsettings-schemas/${pkgs.gtk3.name}/glib-2.0/schemas"
    export XDG_DATA_DIRS="${pkgs.gsettings-desktop-schemas}/share:${pkgs.gtk3}/share:${pkgs.adwaita-icon-theme}/share:${pkgs.hicolor-icon-theme}/share:${pkgs.gdk-pixbuf}/share:${pkgs.librsvg}/share:${pkgs.shared-mime-info}/share''${XDG_DATA_DIRS:+:$XDG_DATA_DIRS}"
    export GIO_EXTRA_MODULES="${pkgs.glib-networking}/lib/gio/modules''${GIO_EXTRA_MODULES:+:$GIO_EXTRA_MODULES}"
    export GDK_PIXBUF_MODULE_FILE="$(echo "${pkgs.gdk-pixbuf}"/lib/gdk-pixbuf-2.0/*/loaders.cache)"
  '';
}
