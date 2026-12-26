"""The repairs line as a folder `adk run` and `adk web` can load: they look for `root_agent`."""
from wrenfield.agents import repairs_line

root_agent = repairs_line.build(confirm=False)
