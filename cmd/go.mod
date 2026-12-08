module github.com/easydev-org/easy-registry/cmd

go 1.26.5

require (
	github.com/easydev-org/easy-registry/apk v0.0.0
	github.com/easydev-org/easy-registry/arch v0.0.0-00010101000000-000000000000
	github.com/easydev-org/easy-registry/cargo v0.0.0
	github.com/easydev-org/easy-registry/composer v0.0.0
	github.com/easydev-org/easy-registry/conan v0.0.0
	github.com/easydev-org/easy-registry/conda v0.0.0
	github.com/easydev-org/easy-registry/core v0.14.0
	github.com/easydev-org/easy-registry/debian v0.0.0
	github.com/easydev-org/easy-registry/generic v0.0.0
	github.com/easydev-org/easy-registry/gitlfs v0.0.0
	github.com/easydev-org/easy-registry/go v0.0.0
	github.com/easydev-org/easy-registry/helm v0.0.0
	github.com/easydev-org/easy-registry/hex v0.0.0
	github.com/easydev-org/easy-registry/httpcache v0.0.0
	github.com/easydev-org/easy-registry/huggingface v0.0.0
	github.com/easydev-org/easy-registry/ivy v0.0.0
	github.com/easydev-org/easy-registry/maven v0.0.0
	github.com/easydev-org/easy-registry/nix v0.0.0
	github.com/easydev-org/easy-registry/npm v0.0.0
	github.com/easydev-org/easy-registry/nuget v0.0.0
	github.com/easydev-org/easy-registry/oci v0.0.0
	github.com/easydev-org/easy-registry/protobuf v0.0.0
	github.com/easydev-org/easy-registry/pub v0.0.0
	github.com/easydev-org/easy-registry/pypi v0.0.0
	github.com/easydev-org/easy-registry/rpm v0.0.0
	github.com/easydev-org/easy-registry/rubygems v0.0.0
	github.com/easydev-org/easy-registry/swiftpm v0.0.0
	github.com/easydev-org/easy-registry/system v0.0.0
	github.com/easydev-org/easy-registry/targets v0.1.2
)

require (
	github.com/aws/aws-sdk-go-v2 v1.47.0 // indirect
	github.com/aws/aws-sdk-go-v2/aws/protocol/eventstream v1.7.20 // indirect
	github.com/aws/aws-sdk-go-v2/credentials v1.20.5 // indirect
	github.com/aws/aws-sdk-go-v2/internal/configsources v1.5.3 // indirect
	github.com/aws/aws-sdk-go-v2/internal/endpoints/v2 v2.8.3 // indirect
	github.com/aws/aws-sdk-go-v2/internal/v4a v1.5.3 // indirect
	github.com/aws/aws-sdk-go-v2/service/internal/accept-encoding v1.13.19 // indirect
	github.com/aws/aws-sdk-go-v2/service/internal/checksum v1.11.3 // indirect
	github.com/aws/aws-sdk-go-v2/service/internal/presigned-url v1.14.3 // indirect
	github.com/aws/aws-sdk-go-v2/service/internal/s3shared v1.20.3 // indirect
	github.com/aws/aws-sdk-go-v2/service/s3 v1.113.1 // indirect
	github.com/aws/smithy-go v1.28.1 // indirect
)

require (
	filippo.io/edwards25519 v1.1.0 // indirect
	github.com/dustin/go-humanize v1.0.1 // indirect
	github.com/easydev-org/easy-registry/netcache v0.1.0
	github.com/easydev-org/easy-registry/s3blob v0.0.0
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
	github.com/ulikunitz/xz v0.5.16 // indirect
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

replace (
	github.com/easydev-org/easy-registry/apk => ../apk
	github.com/easydev-org/easy-registry/cargo => ../cargo
	github.com/easydev-org/easy-registry/composer => ../composer
	github.com/easydev-org/easy-registry/conan => ../conan
	github.com/easydev-org/easy-registry/conda => ../conda
	github.com/easydev-org/easy-registry/core => ../core
	github.com/easydev-org/easy-registry/debian => ../debian
	github.com/easydev-org/easy-registry/generic => ../generic
	github.com/easydev-org/easy-registry/gitlfs => ../gitlfs
	github.com/easydev-org/easy-registry/go => ../go
	github.com/easydev-org/easy-registry/helm => ../helm
	github.com/easydev-org/easy-registry/hex => ../hex
	github.com/easydev-org/easy-registry/httpcache => ../httpcache
	github.com/easydev-org/easy-registry/huggingface => ../huggingface
	github.com/easydev-org/easy-registry/ivy => ../ivy
	github.com/easydev-org/easy-registry/maven => ../maven
	github.com/easydev-org/easy-registry/nix => ../nix
	github.com/easydev-org/easy-registry/npm => ../npm
	github.com/easydev-org/easy-registry/nuget => ../nuget
	github.com/easydev-org/easy-registry/oci => ../oci
	github.com/easydev-org/easy-registry/protobuf => ../protobuf
	github.com/easydev-org/easy-registry/pub => ../pub
	github.com/easydev-org/easy-registry/pypi => ../pypi
	github.com/easydev-org/easy-registry/rpm => ../rpm
	github.com/easydev-org/easy-registry/rubygems => ../rubygems
	github.com/easydev-org/easy-registry/swiftpm => ../swiftpm
	github.com/easydev-org/easy-registry/system => ../system
	github.com/easydev-org/easy-registry/targets => ../targets
)

replace github.com/easydev-org/easy-registry/netcache => ../netcache

replace github.com/easydev-org/easy-registry/s3blob => ../s3blob

replace github.com/easydev-org/easy-registry/arch => ../arch
