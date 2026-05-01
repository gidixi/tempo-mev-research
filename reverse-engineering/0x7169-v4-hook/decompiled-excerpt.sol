// SPDX-License-Identifier: MIT
pragma solidity >=0.8.0;

/// @title            Decompiled Contract
/// @author           Jonathan Becker <jonathan@jbecker.dev>
/// @custom:version   heimdall-rs v0.9.2
///
/// @notice           This contract was decompiled using the heimdall-rs decompiler.
///                     It was generated directly by tracing the EVM opcodes from this contract.
///                     As a result, it may not compile or even be valid solidity code.
///                     Despite this, it should be obvious what each function does. Overall
///                     logic should have been preserved throughout decompiling.
///
/// @custom:github    You can find the open-source decompiler here:
///                       https://heimdall.rs

contract DecompiledContract {
    uint256 public constant poolManager = 293345342636254852484615513651363843739242229801;
    bool public constant getHookPermissions = 0xBool(true);
    uint256 public constant unresolved_5c128225 = 1271677694201010254022932798779500166517027241984;
    
    bytes32 store_f;
    mapping(bytes32 => bytes32) storage_map_a;
    mapping(bytes32 => bytes32) storage_map_e;
    address public unresolved_3f7d1179;
    mapping(bytes32 => bytes32) storage_map_b;
    mapping(bytes32 => bytes32) storage_map_d;
    
    event Event_9aafce81();
    error LiquidityNotAllowed();
    
    /// @custom:selector    0xcd272714
    /// @custom:signature   Unresolved_cd272714(uint256 arg0, uint256 arg1, uint256 arg2) public payable returns (address)
    /// @param              arg0 ["uint256", "bytes32", "int256"]
    /// @param              arg1 ["uint256", "bytes32", "int256"]
    /// @param              arg2 ["uint256", "bytes32", "int256"]
    function Unresolved_cd272714(uint256 arg0, uint256 arg1, uint256 arg2) public payable returns (address) {
        require(arg0 == arg0);
        uint256 var_a = arg2;
        var_b = 0x02;
        require(address(storage_map_a[var_a]), CustomError_54ada055());
        require(arg0, CustomError_54ada055());
        require(arg0, CustomError_54ada055());
        require(!(arg1 < 0), CustomError_54ada055());
        require(arg1 - 0x8000000000000000000000000000000000000000000000000000000000000000, CustomError_54ada055());
        var_a = 0x4e487b7100000000000000000000000000000000000000000000000000000000;
        var_c = 0x11;
        require(!((0 - arg1) > 0xffffffffffffffffffffffffffffffff), CustomError_54ada055());
        var_d = 0x54ada05500000000000000000000000000000000000000000000000000000000;
        var_d = 0xe7c98f1a00000000000000000000000000000000000000000000000000000000;
        uint256 var_e = address(storage_map_a[var_a]);
        uint256 var_f = address(storage_map_b[var_a]);
        uint256 var_g = address(0 - arg1);
        (bool success, bytes memory ret0) = address(0xdec0000000000000000000000000000000000000).Unresolved_e7c98f1a(var_e); // staticcall
        uint256 var_h = var_h + (uint248(ret0.length + 0x1f));
        require(!((var_h + ret0.length) - var_h) < 0x20);
        require(var_h.length == (address(var_h.length)));
        uint256 var_i = arg2;
        var_j = 0x06;
        uint256 var_k = ((0x40 + (0x20 + var_h)) - var_h) - 0x20;
        var_h = 0x40 + (0x20 + var_h);
        var_l = 0x1e2eaeaf00000000000000000000000000000000000000000000000000000000;
        var_m = keccak256(var_n);
        (bool success, bytes memory ret0) = address(0x33620f62c5b9b2086dd6b62f4a297a9f30347029).Unresolved_1e2eaeaf(var_m); // staticcall
        var_h = var_h + (uint248(ret0.length + 0x1f));
        require(!((var_h + ret0.length) - var_h) < 0x20);
        require(arg0);
        require(0 - (uint24(uint16(uint16(var_h.length >> 0xb8)))));
        uint256 var_o = address(var_h.length);
        return address(var_h.length);
        require(!arg1 < 0);
        require(0x0f4240 > ((address(var_h.length) * (uint24(uint16(uint16(var_h.length >> 0xb8)))) % 0xffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff) - (uint24(uint16(uint16(var_h.length >> 0xb8))) * (address(var_h.length))) - ((address(var_h.length) * (uint24(uint16(uint16(var_h.length >> 0xb8)))) % 0xffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff) < (uint24(uint16(uint16(var_h.length >> 0xb8))) * (address(var_h.length))))));
        require(0 - ((address(var_h.length) * (uint24(uint16(uint16(var_h.length >> 0xb8)))) % 0xffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff) - (uint24(uint16(uint16(var_h.length >> 0xb8))) * (address(var_h.length))) - ((address(var_h.length) * (uint24(uint16(uint16(var_h.length >> 0xb8)))) % 0xffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff) < (uint24(uint16(uint16(var_h.length >> 0xb8))) * (address(var_h.length))))));
        require(0x0f4240);
        var_a = 0x4e487b7100000000000000000000000000000000000000000000000000000000;
        var_c = 0x12;
        require(!(address(var_h.length) * (uint24(uint16(uint16(var_h.length >> 0xb8))))) % 0x0f4240);
        require(0x01 + ((uint24(uint16(uint16(var_h.length >> 0xb8))) * (address(var_h.length)) - (address(var_h.length) * (uint24(uint16(uint16(var_h.length >> 0xb8)))) % 0x0f4240) / 0x40) | ((address(var_h.length) * (uint24(uint16(uint16(var_h.length >> 0xb8)))) % 0xffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff) - (uint24(uint16(uint16(var_h.length >> 0xb8))) * (address(var_h.length))) - ((address(var_h.length) * (uint24(uint16(uint16(var_h.length >> 0xb8)))) % 0xffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff) < (uint24(uint16(uint16(var_h.length >> 0xb8))) * (address(var_h.length)))) - ((address(var_h.length) * (uint24(uint16(uint16(var_h.length >> 0xb8)))) % 0x0f4240) > (uint24(uint16(uint16(var_h.length >> 0xb8))) * (address(var_h.length)))) * 0x0400000000000000000000000000000000000000000000000000000000000000) * 0xde8f6cefed634549b62c77574f722e1ac57e23f24d8fd5cb790fb65668c26139));
        if (!arg1 < 0) {
        }
        require(!arg1 < 0);
        require(!(address(var_h.length) - ((uint24(uint16(uint16(var_h.length >> 0xb8))) * (address(var_h.length)) - (address(var_h.length) * (uint24(uint16(uint16(var_h.length >> 0xb8)))) % 0x0f4240) / 0x40) | ((address(var_h.length) * (uint24(uint16(uint16(var_h.length >> 0xb8)))) % 0xffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff) - (uint24(uint16(uint16(var_h.length >> 0xb8))) * (address(var_h.length))) - ((address(var_h.length) * (uint24(uint16(uint16(var_h.length >> 0xb8)))) % 0xffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff) < (uint24(uint16(uint16(var_h.length >> 0xb8))) * (address(var_h.length)))) - ((address(var_h.length) * (uint24(uint16(uint16(var_h.length >> 0xb8)))) % 0x0f4240) > (uint24(uint16(uint16(var_h.length >> 0xb8))) * (address(var_h.length)))) * 0x0400000000000000000000000000000000000000000000000000000000000000) * 0xde8f6cefed634549b62c77574f722e1ac57e23f24d8fd5cb790fb65668c26139)) > (address(var_h.length)));
        var_a = 0x4e487b7100000000000000000000000000000000000000000000000000000000;
        var_c = 0x11;
        var_o = (address(var_h.length)) - ((uint24(uint16(uint16(var_h.length >> 0xb8))) * (address(var_h.length)) - (address(var_h.length) * (uint24(uint16(uint16(var_h.length >> 0xb8)))) % 0x0f4240) / 0x40) | ((address(var_h.length) * (uint24(uint16(uint16(var_h.length >> 0xb8)))) % 0xffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff) - (uint24(uint16(uint16(var_h.length >> 0xb8))) * (address(var_h.length))) - ((address(var_h.length) * (uint24(uint16(uint16(var_h.length >> 0xb8)))) % 0xffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff) < (uint24(uint16(uint16(var_h.length >> 0xb8))) * (address(var_h.length)))) - ((address(var_h.length) * (uint24(uint16(uint16(var_h.length >> 0xb8)))) % 0x0f4240) > (uint24(uint16(uint16(var_h.length >> 0xb8))) * (address(var_h.length)))) * 0x0400000000000000000000000000000000000000000000000000000000000000) * 0xde8f6cefed634549b62c77574f722e1ac57e23f24d8fd5cb790fb65668c26139);
        return (address(var_h.length)) - ((uint24(uint16(uint16(var_h.length >> 0xb8))) * (address(var_h.length)) - (address(var_h.length) * (uint24(uint16(uint16(var_h.length >> 0xb8)))) % 0x0f4240) / 0x40) | ((address(var_h.length) * (uint24(uint16(uint16(var_h.length >> 0xb8)))) % 0xffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff) - (uint24(uint16(uint16(var_h.length >> 0xb8))) * (address(var_h.length))) - ((address(var_h.length) * (uint24(uint16(uint16(var_h.length >> 0xb8)))) % 0xffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff) < (uint24(uint16(uint16(var_h.length >> 0xb8))) * (address(var_h.length)))) - ((address(var_h.length) * (uint24(uint16(uint16(var_h.length >> 0xb8)))) % 0x0f4240) > (uint24(uint16(uint16(var_h.length >> 0xb8))) * (address(var_h.length)))) * 0x0400000000000000000000000000000000000000000000000000000000000000) * 0xde8f6cefed634549b62c77574f722e1ac57e23f24d8fd5cb790fb65668c26139);
        require(!(address(var_h.length)) > (((uint24(uint16(uint16(var_h.length >> 0xb8))) * (address(var_h.length)) - (address(var_h.length) * (uint24(uint16(uint16(var_h.length >> 0xb8)))) % 0x0f4240) / 0x40) | ((address(var_h.length) * (uint24(uint16(uint16(var_h.length >> 0xb8)))) % 0xffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff) - (uint24(uint16(uint16(var_h.length >> 0xb8))) * (address(var_h.length))) - ((address(var_h.length) * (uint24(uint16(uint16(var_h.length >> 0xb8)))) % 0xffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff) < (uint24(uint16(uint16(var_h.length >> 0xb8))) * (address(var_h.length)))) - ((address(var_h.length) * (uint24(uint16(uint16(var_h.length >> 0xb8)))) % 0x0f4240) > (uint24(uint16(uint16(var_h.length >> 0xb8))) * (address(var_h.length)))) * 0x0400000000000000000000000000000000000000000000000000000000000000) * 0xde8f6cefed634549b62c77574f722e1ac57e23f24d8fd5cb790fb65668c26139) + (address(var_h.length))));
        var_a = 0x4e487b7100000000000000000000000000000000000000000000000000000000;
        var_c = 0x11;
        var_o = ((uint24(uint16(uint16(var_h.length >> 0xb8))) * (address(var_h.length)) - (address(var_h.length) * (uint24(uint16(uint16(var_h.length >> 0xb8)))) % 0x0f4240) / 0x40) | ((address(var_h.length) * (uint24(uint16(uint16(var_h.length >> 0xb8)))) % 0xffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff) - (uint24(uint16(uint16(var_h.length >> 0xb8))) * (address(var_h.length))) - ((address(var_h.length) * (uint24(uint16(uint16(var_h.length >> 0xb8)))) % 0xffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff) < (uint24(uint16(uint16(var_h.length >> 0xb8))) * (address(var_h.length)))) - ((address(var_h.length) * (uint24(uint16(uint16(var_h.length >> 0xb8)))) % 0x0f4240) > (uint24(uint16(uint16(var_h.length >> 0xb8))) * (address(var_h.length)))) * 0x0400000000000000000000000000000000000000000000000000000000000000) * 0xde8f6cefed634549b62c77574f722e1ac57e23f24d8fd5cb790fb65668c26139) + (address(var_h.length));
        return ((uint24(uint16(uint16(var_h.length >> 0xb8))) * (address(var_h.length)) - (address(var_h.length) * (uint24(uint16(uint16(var_h.length >> 0xb8)))) % 0x0f4240) / 0x40) | ((address(var_h.length) * (uint24(uint16(uint16(var_h.length >> 0xb8)))) % 0xffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff) - (uint24(uint16(uint16(var_h.length >> 0xb8))) * (address(var_h.length))) - ((address(var_h.length) * (uint24(uint16(uint16(var_h.length >> 0xb8)))) % 0xffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff) < (uint24(uint16(uint16(var_h.length >> 0xb8))) * (address(var_h.length)))) - ((address(var_h.length) * (uint24(uint16(uint16(var_h.length >> 0xb8)))) % 0x0f4240) > (uint24(uint16(uint16(var_h.length >> 0xb8))) * (address(var_h.length)))) * 0x0400000000000000000000000000000000000000000000000000000000000000) * 0xde8f6cefed634549b62c77574f722e1ac57e23f24d8fd5cb790fb65668c26139) + (address(var_h.length));
        require(0x0f4240);
        var_a = 0x4e487b7100000000000000000000000000000000000000000000000000000000;
        var_c = 0x12;
        require(!(0x0f4240 - (uint24(uint16(uint16(var_h.length >> 0xb8))))) > 0x0f4240);
        var_a = 0x4e487b7100000000000000000000000000000000000000000000000000000000;
        var_c = 0x11;
        require(!(arg1 < 0), CustomError_9c8787c0());
        require(arg1 - 0x8000000000000000000000000000000000000000000000000000000000000000, CustomError_9c8787c0());
        var_a = 0x4e487b7100000000000000000000000000000000000000000000000000000000;
