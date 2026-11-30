
build:
	cargo build

clean:
	rm -rf target/release

release:
	cargo build --release
