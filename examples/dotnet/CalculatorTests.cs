using System;
using Xunit;

namespace CalculatorLab;

public class CalculatorTests
{
    [Fact]
    public void Add_UsesDecimalPrecision() => Assert.Equal(0.3m, Calculator.Add(0.1m, 0.2m));

    [Fact]
    public void Subtract_PreservesOrder() => Assert.Equal(6m, Calculator.Subtract(10, 4));

    [Fact]
    public void Multiply_ByZero() => Assert.Equal(0m, Calculator.Multiply(7, 0));

    [Fact]
    public void Divide_ReturnsFraction() => Assert.Equal(3.5m, Calculator.Divide(7, 2));

    [Fact]
    public void Multiply_TwoNegatives() => Assert.Equal(12m, Calculator.Multiply(-3, -4));

    [Fact]
    public void Divide_ByZeroThrows() =>
        Assert.Throws<DivideByZeroException>(() => { _ = Calculator.Divide(10, 0); });
}
