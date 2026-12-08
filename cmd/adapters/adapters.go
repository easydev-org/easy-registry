// Package adapters blank-imports third-party protocol adapter packages so
// their Register() calls (via init) are pulled into the binary. To enable a
// protocol, add an import here and rebuild.
package adapters

import (
	_ "github.com/easydev-org/easy-registry/apk"
	_ "github.com/easydev-org/easy-registry/cargo"
	_ "github.com/easydev-org/easy-registry/composer"
	_ "github.com/easydev-org/easy-registry/conan"
	_ "github.com/easydev-org/easy-registry/conda"
	_ "github.com/easydev-org/easy-registry/debian"
	_ "github.com/easydev-org/easy-registry/arch"
	_ "github.com/easydev-org/easy-registry/generic"
	_ "github.com/easydev-org/easy-registry/gitlfs"
	_ "github.com/easydev-org/easy-registry/go"
	_ "github.com/easydev-org/easy-registry/helm"
	_ "github.com/easydev-org/easy-registry/hex"
	_ "github.com/easydev-org/easy-registry/httpcache"
	_ "github.com/easydev-org/easy-registry/huggingface"
	_ "github.com/easydev-org/easy-registry/ivy"
	_ "github.com/easydev-org/easy-registry/maven"
	_ "github.com/easydev-org/easy-registry/netcache"
	_ "github.com/easydev-org/easy-registry/nix"
	_ "github.com/easydev-org/easy-registry/npm"
	_ "github.com/easydev-org/easy-registry/nuget"
	_ "github.com/easydev-org/easy-registry/oci"
	_ "github.com/easydev-org/easy-registry/protobuf"
	_ "github.com/easydev-org/easy-registry/pub"
	_ "github.com/easydev-org/easy-registry/pypi"
	_ "github.com/easydev-org/easy-registry/rpm"
	_ "github.com/easydev-org/easy-registry/rubygems"
	_ "github.com/easydev-org/easy-registry/s3blob"
	_ "github.com/easydev-org/easy-registry/swiftpm"
	_ "github.com/easydev-org/easy-registry/system"
)
