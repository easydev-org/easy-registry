module github.com/easydev-org/easy-registry/cmd

go 1.26.5

require (
	github.com/easydev-org/easy-registry-apk v0.1.0
	github.com/easydev-org/easy-registry-arch v0.1.0
	github.com/easydev-org/easy-registry-aur v0.1.0
	github.com/easydev-org/easy-registry-bazel v0.1.0
	github.com/easydev-org/easy-registry-cargo v0.1.0
	github.com/easydev-org/easy-registry-composer v0.1.0
	github.com/easydev-org/easy-registry-conan v0.1.0
	github.com/easydev-org/easy-registry-conda v0.1.0
	github.com/easydev-org/easy-registry-cpan v0.1.0
	github.com/easydev-org/easy-registry-cran v0.1.0
	github.com/easydev-org/easy-registry-debian v0.1.0
	github.com/easydev-org/easy-registry-generic v0.1.0
	github.com/easydev-org/easy-registry-gitlfs v0.1.0
	github.com/easydev-org/easy-registry-go v0.1.0
	github.com/easydev-org/easy-registry-hackage v0.1.0
	github.com/easydev-org/easy-registry-helm v0.1.0
	github.com/easydev-org/easy-registry-hex v0.1.0
	github.com/easydev-org/easy-registry-huggingface v0.1.0
	github.com/easydev-org/easy-registry-ivy v0.1.0
	github.com/easydev-org/easy-registry-jenkins v0.1.0
	github.com/easydev-org/easy-registry-juliapkg v0.1.0
	github.com/easydev-org/easy-registry-luarocks v0.1.0
	github.com/easydev-org/easy-registry-maven v0.1.0
	github.com/easydev-org/easy-registry-netcache v0.1.0
	github.com/easydev-org/easy-registry-nix v0.1.0
	github.com/easydev-org/easy-registry-npm v0.1.0
	github.com/easydev-org/easy-registry-nuget v0.1.0
	github.com/easydev-org/easy-registry-oci v0.1.0
	github.com/easydev-org/easy-registry-opam v0.1.0
	github.com/easydev-org/easy-registry-protobuf v0.1.0
	github.com/easydev-org/easy-registry-pub v0.1.0
	github.com/easydev-org/easy-registry-pypi v0.1.0
	github.com/easydev-org/easy-registry-rpm v0.1.0
	github.com/easydev-org/easy-registry-rubygems v0.1.0
	github.com/easydev-org/easy-registry-s3blob v0.1.0
	github.com/easydev-org/easy-registry-stackage v0.1.0
	github.com/easydev-org/easy-registry-swiftpm v0.1.0
	github.com/easydev-org/easy-registry-system v0.1.0
	github.com/easydev-org/easy-registry/core v0.14.0
)

require (
	github.com/aws/aws-sdk-go-v2 v1.49.0 // indirect
	github.com/aws/aws-sdk-go-v2/aws/protocol/eventstream v1.7.29 // indirect
	github.com/aws/aws-sdk-go-v2/credentials v1.21.8 // indirect
	github.com/aws/aws-sdk-go-v2/internal/configsources v1.5.15 // indirect
	github.com/aws/aws-sdk-go-v2/internal/endpoints/v2 v2.8.15 // indirect
	github.com/aws/aws-sdk-go-v2/internal/v4a v1.5.15 // indirect
	github.com/aws/aws-sdk-go-v2/service/internal/accept-encoding v1.13.27 // indirect
	github.com/aws/aws-sdk-go-v2/service/internal/checksum v1.11.16 // indirect
	github.com/aws/aws-sdk-go-v2/service/internal/presigned-url v1.14.15 // indirect
	github.com/aws/aws-sdk-go-v2/service/internal/s3shared v1.20.15 // indirect
	github.com/aws/aws-sdk-go-v2/service/s3 v1.117.1 // indirect
	github.com/aws/smithy-go v1.28.11 // indirect
)

require (
	filippo.io/edwards25519 v1.1.0 // indirect
	github.com/dustin/go-humanize v1.0.1 // indirect
	github.com/easydev-org/easy-registry-httpcache v0.2.0 // indirect
	github.com/glebarez/go-sqlite v1.21.2 // indirect
	github.com/glebarez/sqlite v1.11.0 // indirect
	github.com/go-sql-driver/mysql v1.8.1 // indirect
	github.com/google/uuid v1.6.0 // indirect
	github.com/jackc/pgpassfile v1.0.0 // indirect
	github.com/jackc/pgservicefile v0.0.0-20240606120523-5a60cdf6a761 // indirect
	github.com/jackc/pgx/v5 v5.10.0 // indirect
	github.com/jackc/puddle/v2 v2.2.2 // indirect
	github.com/jinzhu/inflection v1.0.0 // indirect
	github.com/jinzhu/now v1.1.5 // indirect
	github.com/mattn/go-isatty v0.0.24 // indirect
	github.com/ncruces/go-strftime v1.0.0 // indirect
	github.com/remyoudompheng/bigfft v0.0.0-20230129092748-24d4a6f8daec // indirect
	github.com/ulikunitz/xz v0.5.18 // indirect
	golang.org/x/sync v0.22.0 // indirect
	golang.org/x/sys v0.47.0 // indirect
	golang.org/x/text v0.29.0 // indirect
	gorm.io/driver/mysql v1.6.0 // indirect
	gorm.io/driver/postgres v1.6.2 // indirect
	gorm.io/gorm v1.31.2 // indirect
	modernc.org/libc v1.75.6 // indirect
	modernc.org/mathutil v1.7.1 // indirect
	modernc.org/memory v1.12.1 // indirect
	modernc.org/sqlite v1.58.0 // indirect
)

replace github.com/easydev-org/easy-registry/core => ../core
