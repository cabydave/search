#!/usr/bin/env swift
// Vygeneruje ikonu do SvetDnes/Resources/Assets.xcassets/AppIcon.appiconset.
//
//     swift Tools/MakeIcon.swift .
//
// Stejná mřížka 1024 a stejné přihrádky jako MarkGeometry v Views/Mark.swift.
// Core Graphics počítá y nahoru, SwiftUI dolů – proto 1024 − y.
//
// Plné barvy na plném podkladu, žádný přechod ani záře: ikona musí obstát
// sama, měkké světlo je nejlevnější cesta k „vygenerovanému“ vzhledu.

import AppKit
import CoreGraphics
import Foundation

let size = 1024.0
let bars: [CGRect] = [
    CGRect(x: 205, y: 239, width: 614, height: 171),
    CGRect(x: 205, y: 461, width: 444, height: 137),
    CGRect(x: 205, y: 649, width: 290, height: 137),
]

func rgb(_ hex: UInt32, _ alpha: CGFloat = 1) -> CGColor {
    CGColor(red: CGFloat((hex >> 16) & 0xFF) / 255, green: CGFloat((hex >> 8) & 0xFF) / 255,
            blue: CGFloat(hex & 0xFF) / 255, alpha: alpha)
}

enum Variant: CaseIterable {
    case light, dark, tinted

    var background: CGColor? {
        switch self {
        case .light: return rgb(0x1E1E1E)
        case .dark: return rgb(0x0C0C0B)
        case .tinted: return nil
        }
    }

    var top: CGColor {
        switch self {
        case .light: return rgb(0x9FCC5E)
        case .dark: return rgb(0xA6D466)
        case .tinted: return CGColor(gray: 1, alpha: 1)
        }
    }

    var rest: CGColor {
        switch self {
        case .light, .dark: return rgb(0xF2F2F0)
        case .tinted: return CGColor(gray: 1, alpha: 0.55)
        }
    }

    var filename: String {
        switch self {
        case .light: return "icon-light.png"
        case .dark: return "icon-dark.png"
        case .tinted: return "icon-tinted.png"
        }
    }
}

func draw(_ variant: Variant) -> CGImage {
    let space = CGColorSpace(name: CGColorSpace.sRGB)!
    let ctx = CGContext(data: nil, width: Int(size), height: Int(size),
                        bitsPerComponent: 8, bytesPerRow: 0, space: space,
                        bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue)!

    if let background = variant.background {
        ctx.setFillColor(background)
        ctx.fill(CGRect(x: 0, y: 0, width: size, height: size))
    }

    for (index, bar) in bars.enumerated() {
        let rect = CGRect(x: bar.minX, y: size - bar.maxY, width: bar.width, height: bar.height)
        let radius = bar.height / 2
        ctx.addPath(CGPath(roundedRect: rect, cornerWidth: radius, cornerHeight: radius, transform: nil))
        ctx.setFillColor(index == 0 ? variant.top : variant.rest)
        ctx.fillPath()
    }
    return ctx.makeImage()!
}

let root = URL(fileURLWithPath: CommandLine.arguments.count > 1
               ? CommandLine.arguments[1]
               : FileManager.default.currentDirectoryPath)
let out = root.appendingPathComponent("SvetDnes/Resources/Assets.xcassets/AppIcon.appiconset")

for variant in Variant.allCases {
    let rep = NSBitmapImageRep(cgImage: draw(variant))
    rep.size = NSSize(width: size, height: size)
    try rep.representation(using: .png, properties: [:])!.write(to: out.appendingPathComponent(variant.filename))
    print("wrote \(variant.filename)")
}
