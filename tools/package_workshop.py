"""Verify and copy the exact local playtest package. Nothing is published."""
if __package__:
    from .package import main
else:
    from package import main


if __name__ == "__main__":
    main(workshop=True)
