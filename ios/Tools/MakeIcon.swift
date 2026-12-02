#!/usr/bin/env swift
// Vygeneruje ikonu do SvetDnes/Resources/Assets.xcassets/AppIcon.appiconset.
//
//     swift Tools/MakeIcon.swift .
//
// Stejná mřížka 1024 a stejná čísla jako MarkGeometry v Views/Mark.swift.
// Core Graphics počítá y nahoru, SwiftUI dolů – proto 1024 − y.
//
// Žádná záře, žádný bloom ani opar kolem tečky: plná barva na plném podkladu
// musí obstát sama. Měkké světlo kolem tvaru je nejlevnější způsob, jak
// ikona začne vypadat vygenerovaně, ne nakresleně.

import AppKit
import CoreGraphics
import Foundation

let size = 1024.0
let center = CGPoint(x: 512, y: 1024 - 548)
let radius = 300.0
let thickness = 92.0
let dotAngle = 45.0            // v CG souřadnicích nahoru = kladný úhel
let dotRadius = 88.0
let gap = 30.0

// Ikona má kolem značky víc vzduchu než aplikace: značka zabírá ~64 % plochy.
let iconScale = 0.80
func s(_ p: CGPoint) -> CGPoint {
    CGPoint(x: 512 + (p.x - 512) * iconScale, y: 512 + (p.y - 512) * iconScale)
}

var dotCenter: CGPoint {
    let a = dotAngle * .pi / 180
    return CGPoint(x: center.x + radius * cos(a), y: center.y + radius * sin(a))
}

enum Variant: CaseIterable {
    case light, dark, tinted

    var background: [CGColor]? {
        switch self {
        case .light:
            return [CGColor(red: 0.098, green: 0.141, blue: 0.231, alpha: 1),
                    CGColor(red: 0.031, green: 0.047, blue: 0.086, alpha: 1)]
        case .dark:
            return [CGColor(red: 0.055, green: 0.071, blue: 0.110, alpha: 1),
                    CGColor(red: 0.012, green: 0.016, blue: 0.027, alpha: 1)]
        case .tinted:
            return nil
        }
    }

    var ring: CGColor { CGColor(red: 1, green: 1, blue: 1, alpha: 1) }

    var dot: CGColor {
        switch self {
        case .light: return CGColor(red: 1.000, green: 0.373, blue: 0.290, alpha: 1)
        case .dark: return CGColor(red: 1.000, green: 0.447, blue: 0.369, alpha: 1)
        case .tinted: return CGColor(gray: 1, alpha: 0.6)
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

    if let colors = variant.background {
        let gradient = CGGradient(colorsSpace: space, colors: colors as CFArray, locations: [0, 1])!
        ctx.drawLinearGradient(gradient, start: CGPoint(x: 0, y: size), end: CGPoint(x: size, y: 0), options: [])
    }

    let c = s(center)
    let r = radius * iconScale
    let d = s(dotCenter)
    let dr = dotRadius * iconScale

    // Kruh s výřezem kolem tečky – stejné úhly jako MarkRing v aplikaci.
    let half = 2 * asin(min(1, (dotRadius + gap + thickness / 2) / (2 * radius))) * 180 / .pi
    let start = (dotAngle - half) * .pi / 180
    let end = (dotAngle - 360 + half) * .pi / 180
    ctx.setLineCap(.round)
    ctx.setLineWidth(thickness * iconScale)
    ctx.setStrokeColor(variant.ring)
    ctx.addArc(center: c, radius: r, startAngle: start, endAngle: end, clockwise: true)
    ctx.strokePath()

    ctx.setFillColor(variant.dot)
    ctx.fillEllipse(in: CGRect(x: d.x - dr, y: d.y - dr, width: dr * 2, height: dr * 2))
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
