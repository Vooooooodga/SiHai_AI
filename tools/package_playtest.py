"""Package the current cross-platform mod. No additional files are needed."""
if __package__:
    from .package import main
else:
    from package import main


if __name__ == "__main__":
    main()
