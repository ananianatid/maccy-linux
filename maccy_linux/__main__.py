import os
import sys

# GNOME's compositor only lets X11 (XWayland) clients observe clipboard
# changes in the background, so the GDK backend must be chosen before GTK loads.
os.environ["GDK_BACKEND"] = "x11"

from .app import main  # noqa: E402

sys.exit(main(sys.argv))
